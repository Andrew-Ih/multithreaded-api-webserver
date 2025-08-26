import socket
import select
import argparse
import sys
import os
import re        # good for matching things!
import uuid      # unique ID stuff
import json
import tempfile  # unique ID stuff
import time      # for timeouts
import random    # unique ID stuff (but a bad one), or load balancing
import traceback # helpful for debugging! Though you should probably pull this out before you submit
import threading
from urllib.parse import unquote

HOST = '127.0.0.1'  # Listen on all available interfaces
PORT = 8095       # Web server port
FILESERVER_HOST = 'localhost'  # FileServer address
FILESERVER_PORT = 8096  # FileServer port
FILES_DIR = "static"  # Directory for serving static files
CHUNK_SIZE = 1024  # Define the size of each chunk

clients = {}  # Stores logged-in users (cookies)
download_stats = {}  # {filename: {"count": 0, "total_time": 0, "avg_time": 0}}
cache = {}  # {filename: {"data": b"", "timestamp": time.time()}}
CACHE_EXPIRY = 60  # Cache expiration time in seconds

def parse_multipart_data(content_type, body_bytes):
    """
    Extract raw file bytes from multipart/form-data in 'body_bytes'.
    Returns the file data as a bytes object (no boundaries, no headers).
    """
    # 1) Find boundary from Content-Type: "multipart/form-data; boundary=----WebKitFormBoundary..."
    boundary = None
    if "boundary=" in content_type:
        boundary = content_type.split("boundary=")[1].strip()
        boundary = "--" + boundary  # The actual boundary used in the body

    # 2) If we have a boundary, split the body on it
    file_data = b""
    if boundary:
        parts = body_bytes.split(boundary.encode("latin-1"))
        for part in parts:
            # Each part has a header section, then "\r\n\r\n", then data
            sep_index = part.find(b"\r\n\r\n")
            if sep_index != -1:
                headers_block = part[:sep_index]
                # Check if this part includes 'filename='
                if b"filename=" in headers_block:
                    # The rest after "\r\n\r\n" is the actual file data
                    file_data = part[sep_index+4:]
                    # Some clients add a trailing "\r\n--"
                    if file_data.endswith(b"\r\n"):
                        file_data = file_data[:-2]
                    break
    else:
        # If there's no boundary, the request isn't really multipart
        # (or the Content-Type is missing). 
        # In that case, just return the raw body_bytes (or handle error).
        file_data = body_bytes

    return file_data

def upload_file(local_path, server_filename, session_id):
    """Upload a file to the FileServer in chunks."""
    print(f"Uploading local file: {local_path} as server filename: {server_filename}")

    if not os.path.exists(local_path):
        print(f"File {local_path} not found.")
        return

    try:
        file_size = os.path.getsize(local_path)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((FILESERVER_HOST, FILESERVER_PORT))

        # Send the PUSH command using just the base filename
        sock.sendall(f"PUSH {server_filename} {session_id}".encode('utf-8'))
        response = sock.recv(4096).decode()
        print("Response: " + response)

        # Send file size
        sock.send(str(file_size).encode())

        # Send the file in chunks
        with open(local_path, "rb") as f:
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                sock.sendall(chunk)

        # Read final response from FileServer
        response = sock.recv(1024).decode()
        sock.close()
        return response

    except Exception as e:
        print(f"Error uploading file: {e}")
        return "Upload failed."
    
def display_list(fs_response):
    # Convert plain text response to structured JSON as a dictionary
    file_dict = {}

    for line in fs_response.strip().split("\n"):
        parts = re.split(r" - | Uploaded by | on ", line)

        if len(parts) == 4:
            filename = parts[0].strip()
            size = parts[1].strip().split()[0]  # Extract numeric size only
            owner = parts[2].strip() if parts[2].strip().lower() != "none" else None
            timestamp = parts[3].strip()

            file_dict[filename] = {
                "size": int(size),  
                "owner": owner,  
                "timestamp": timestamp
            }

    json_response = json.dumps(file_dict, indent=4)
    return json_response

def download_file(filename, session_id, client_socket):
    """Download a file from the FileServer and stream it to the client."""
    try:
        current_time = time.time()

        # Check cache
        if filename in cache and current_time - cache[filename]["timestamp"] < CACHE_EXPIRY:
            print(f"Serving {filename} from cache.")
            client_socket.sendall(
                f"HTTP/1.1 200 OK\r\n"
                f"Content-Disposition: attachment; filename=\"{filename}\"\r\n"
                f"Content-Type: application/octet-stream\r\n"
                f"Content-Length: {len(cache[filename]['data'])}\r\n"
                f"\r\n".encode()
            )
            client_socket.sendall(cache[filename]["data"])
            return

        # Connect to FileServer and request the file
        start_time = time.time()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((FILESERVER_HOST, FILESERVER_PORT))
        sock.sendall(f"GET {filename} {session_id}".encode())

        file_size = int(sock.recv(1024).decode().strip())
        received_size = 0
        sock.sendall(b"Ready to receive")

        response_headers = (
            f"HTTP/1.1 200 OK\r\n"
            f"Content-Disposition: attachment; filename=\"{filename}\"\r\n"
            f"Content-Type: application/octet-stream\r\n"
            f"Content-Length: {file_size}\r\n"
            f"\r\n"
        )
        client_socket.sendall(response_headers.encode())

        file_data = b""
        while received_size < file_size:
            chunk = sock.recv(min(CHUNK_SIZE, file_size - received_size))
            if not chunk:
                break
            client_socket.sendall(chunk)
            file_data += chunk
            received_size += len(chunk)

        end_time = time.time()
        elapsed_time = end_time - start_time

        # Cache the file
        cache[filename] = {"data": file_data, "timestamp": time.time()}

        # Update stats
        if filename not in download_stats:
            download_stats[filename] = {"count": 0, "total_time": 0, "avg_time": 0}

        download_stats[filename]["count"] += 1
        download_stats[filename]["total_time"] += elapsed_time
        download_stats[filename]["avg_time"] = download_stats[filename]["total_time"] / download_stats[filename]["count"]

        print(f"File {filename} downloaded. Time taken: {elapsed_time:.3f} seconds.")
        sock.close()

    except Exception as e:
        print(f"Error downloading file: {e}")
        client_socket.sendall(b"HTTP/1.1 500 Internal Server Error\r\n\r\nFailed to download file")
        
def forward_to_fileserver(command):
    """Sends a command to the FileServer and retrieves the response."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.connect((HOST, FILESERVER_PORT))
            sock.sendall(command.encode())
            # print("Command: " + command)
            response = sock.recv(4096).decode()
            # print("Response: " + response)
        return response
    except Exception as e:
        return f"Error communicating with FileServer: {str(e)}"

def handle_client(client_socket):
    """Handles a client connection."""
    try:
        # Read raw data until headers end.
        raw_data = b""
        while b"\r\n\r\n" not in raw_data:
            chunk = client_socket.recv(1024)
            if not chunk:
                break
            raw_data += chunk

        if not raw_data:
            return
        
        # Split raw data into header part and remaining body bytes.
        header_part, body = raw_data.split(b"\r\n\r\n", 1)
        headers = header_part.decode("utf-8")  # decode only the headers
        request_line, *header_lines = headers.split("\r\n")
        method, path, _ = request_line.split()
        headers_dict = {
            k.lower(): v for k, v in (line.split(': ', 1) for line in header_lines if ': ' in line)
        }
        
        # Pass the raw body (as bytes) to handle_api
        if path.startswith("/api/"):
            response = handle_api(method, path, headers_dict, body, client_socket, headers_dict)
        else:
            response = serve_static(path)
        
        client_socket.sendall(response.encode())
    except Exception as e:
        print("Error handling client:", e)
    finally:
        client_socket.close()

def handle_api(method, path, headers, body, client_socket, headers_dict):
    """Handles API requests and forwards necessary ones to FileServer."""
    if path == "/api/login" and method == "POST":
        username = body.strip()
        if username:
            # session_id = str(hash(username))
            session_id = str(uuid.uuid4())  # Generate a unique session ID
            clients[session_id] = username

            fs_response = forward_to_fileserver(f"LOGIN {username} {session_id}")
            return f"HTTP/1.1 200 OK\r\nSet-Cookie: session={session_id}; HttpOnly ; secure\r\n\r\nLogged in"
        return "HTTP/1.1 400 Bad Request\r\n\r\nInvalid username"
    
    elif path == "/api/list" and method == "GET":
        if 'cookie' not in headers or 'session=' not in headers['cookie']:
            return "HTTP/1.1 401 Unauthorized\r\n\r\nLogin required"

        fs_response = forward_to_fileserver("LIST")
        json_response = display_list(fs_response)
        return f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{json_response}"
    
    elif path.startswith("/api/get") and method == "GET":
        filename = path.split("file=")[1]

        # Extract session ID from the cookie
        cookie_header = headers['cookie'] 
        session_id = cookie_header.split("session=")[1].split(";")[0]  

        fs_response = download_file(filename, session_id, client_socket)
        return f"HTTP/1.1 200 OK\r\n\r\n{fs_response}"
    
    elif path.startswith("/api/push") and method == "POST": 
        filename = path.split("file=")[1]
        cookie_header = headers['cookie']
        session_id = cookie_header.split("session=")[1].split(";")[0]

        # 1) Read the Content-Length and grab the entire POST body.
        content_length = int(headers.get("content-length", "0"))
        body_bytes = body.encode('latin-1') if isinstance(body, str) else body
        while len(body_bytes) < content_length:
            body_bytes += client_socket.recv(1024)

        # 2) PARSE MULTIPART HERE
        file_data = parse_multipart_data(headers_dict.get("content-type", ""), body_bytes)
        # ^ This function returns just the raw file bytes.

        # 3) Write only the raw file bytes to a temp file
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, filename)
        with open(temp_path, "wb") as f:
            f.write(file_data)

        # 4) Forward the temp file to FileServer
        server_filename = os.path.basename(filename)
        fs_response = upload_file(local_path=temp_path, server_filename=server_filename, session_id=session_id)
        return f"HTTP/1.1 200 OK\r\n\r\n{fs_response}"
    
    elif path.startswith("/api/delete") and method == "DELETE":
        raw_filename = path.split("file=")[1]

        decoded_filename = unquote(raw_filename)

        cookie_header = headers['cookie']
        session_id = cookie_header.split("session=")[1].split(";")[0]

        fs_response = forward_to_fileserver(f"DELETE {decoded_filename} {session_id}")
        return f"HTTP/1.1 200 OK\r\n\r\n{fs_response}"
    
    elif path.startswith("/api/login") and method == "DELETE":
        if "cookie" in headers and "session=" in headers["cookie"]:
            session_id = headers["cookie"].split("session=")[1].split(";")[0]
            if session_id in clients:
                del clients[session_id]  # Remove session from the server
                
                # Respond with a Set-Cookie header to invalidate the session cookie
                return "HTTP/1.1 200 OK\r\nSet-Cookie: session=; Max-Age=0; HttpOnly; Secure\r\n\r\nLogged out"
        
        return "HTTP/1.1 200 OK\r\n\r\nAlready logged out"
    
    elif path.startswith("/api/check-session") and method == "GET":
        if "cookie" in headers and "session=" in headers["cookie"]:
            session_id = headers["cookie"].split("session=")[1].split(";")[0]
            if session_id in clients:
                return f"HTTP/1.1 200 OK\r\n\r\nValid"
        return "HTTP/1.1 401 Unauthorized\r\n\r\nInvalid session"
    
    elif path.startswith("/api/stats") and method == "GET":
        return f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{json.dumps(download_stats, indent=4)}"
    
    return "HTTP/1.1 404 Not Found\r\n\r\nAPI not found"

def serve_static(path):
    """Serves static files like HTML, CSS, and JavaScript."""
    if path == "/":
        path = "/index.html"
    
    file_path = os.path.join(FILES_DIR, path.lstrip("/"))
    if os.path.exists(file_path):
        with open(file_path, "r") as f:
            content = f.read()
        return f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n{content}"
    else:
        return "HTTP/1.1 404 Not Found\r\n\r\nFile Not Found"

def main():
    """Starts the multi-threaded web server."""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    print(f"Server running on {HOST}:{PORT}")
    
    while True:
        client_sock, _ = server_socket.accept()
        threading.Thread(target=handle_client, args=(client_sock,)).start()

if __name__ == "__main__":
    args = sys.argv
    if len(args) < 4:
        print("Usage: python3 web_server.py <web_server_host> <server_port> <file_server_host>")
        sys.exit(1)
    elif len(args) == 4:
        HOST = args[1]
        FILESERVER_PORT = int(args[2])
        FILESERVER_HOST = args[3]
    main()
