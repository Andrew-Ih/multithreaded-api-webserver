import socket
import os
import sys

# Server details
SERVER_HOST = '127.0.0.1'
# SERVER_HOST = '130.179.28.116'
SERVER_PORT = 8096

DOWNLOAD_DIR = "downloaded"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Change directory for the client
current_directory = os.getcwd()  # Initial directory when the client starts

def send_command(client_socket, command):
    client_socket.sendall(command.encode())
    response = client_socket.recv(4096).decode()
    print(response)
    return response

# CLIENT PUSH 
def push_file(client_socket, filename):
    try:
        file_name = os.path.basename(filename)
        file_size = os.path.getsize(filename)
        print(f"Uploading file '{file_name}' ({file_size / (1024 * 1024):.2f} MB)...")

        # Send only the header first
        header = f"PUSH {file_name} {file_size}\n".encode('utf-8')
        client_socket.sendall(header)

        # Wait for the server to acknowledge the header
        ack = client_socket.recv(1024).decode('utf-8').strip()
        # print(ack)
        print(f"Recieved READY from client")
        if ack != "READY":
            print("Error: Server did not acknowledge file upload.")
            return
        
        print("Server is ready. Uploading file...")

        # Send the file in chunks (recommended for large files)
        with open(filename, 'rb') as f:
            while chunk := f.read(4096):
                    client_socket.sendall(chunk)

        print(f"File '{file_name}' uploaded successfully.")
    except Exception as e:
        print(f"Error during file upload: {e}")
        # client_socket.close()


def get_file(client_socket, filename):
    """Request a file from the server and save it to the 'downloaded' directory."""
    client_socket.sendall(f"GET {filename}\n".encode())  # Send request

    # Ensure complete reading of the OK response first**
    response = b""
    while not response.endswith(b"\n"):  # Read until we get the full response ending with '\n'
        response += client_socket.recv(1)

    response = response.decode().strip()
    print(response)

    if response.startswith("ERROR"):
        print("Error:", response)
        return
    elif response.startswith("OK"):
        parts = response.split()
        if len(parts) < 2:
            print("Error: Invalid server response format.")
            return

        file_size = int(parts[1])
        download_path = os.path.join(DOWNLOAD_DIR, filename)

        with open(download_path, 'wb') as f:
            bytes_received = 0
            while bytes_received < file_size:
                chunk = client_socket.recv(min(4096, file_size - bytes_received))
                f.write(chunk)
                bytes_received += len(chunk)

        print(f"File '{filename}' downloaded successfully ({bytes_received}/{file_size} bytes) to '{DOWNLOAD_DIR}'.")


def delete_file(client_socket, filename):
    """
    Sends a request to delete a file from the server and handles the response.
    """
    client_socket.sendall(f"DELETE {filename}".encode('utf-8'))
    response = client_socket.recv(1024).decode()  # Receive server response
    print(response) 


# Handle ls (list directory) and cd (change directory) commands
def handle_ls():
    """Lists the files in the current directory"""
    try:
        files = os.listdir(current_directory)
        if files:
            print("Files in current directory:")
            for file in files:
                print(f" - {file}")
        else:
            print("No files found in the current directory.")
    except Exception as e:
        print(f"Error listing directory: {e}")


def handle_cd(path):
    """Change current directory"""
    global current_directory
    try:
        # Absolute path handling
        if os.path.isabs(path):
            if os.path.isdir(path):
                current_directory = os.path.abspath(path)  # Ensure it's absolute
                print(f"Changed directory to {current_directory}")
            else:
                print(f"{path} is not a valid directory.")

        # Relative path handling
        else:
            # Join the current directory with the path
            new_path = os.path.join(current_directory, path)
            new_path = os.path.abspath(new_path)  # Get the absolute path
            
            if os.path.isdir(new_path):
                current_directory = new_path
                print(f"Changed directory to {current_directory}")
            else:
                print(f"{new_path} is not a valid directory.")
        
    except Exception as e:
        print(f"Error changing directory: {e}")

# Check if the server is still running or not
def check_server_state(message, client):
    if "SHUTDOWN" in message:
        print("\nError: The Server is no longer running.\nShutting down client.")
        client.close()
        return True


def main():
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((SERVER_HOST, SERVER_PORT))
        print(f"Connected to server at {SERVER_HOST}, port: {SERVER_PORT}")

        message = client_socket.recv(1024).decode()  # Receive message from server
        print("\nServer says:", message)

        while True:  # Keep prompting for login until successful
            login_input = input("Enter login command: ").strip()
            
            if not login_input:
                print("You did not input any command. Please try again.")
                continue  # Go back to the start of the loop
            
            # Send the login information to the server
            client_socket.sendall(login_input.encode("utf-8"))
            message1 = client_socket.recv(1024).decode()
            print("Server says:", message1)

            if message1.startswith("SUCCESSFULLY"):
                break  # Exit the loop when login is successful
            else:
                print("\nInvalid login. Please try again using (LOGIN username).")

        # Login successful, proceed with operations
        while True:
            selected_operation = input("\nEnter operation ('help' for menu): ")    
            parts = selected_operation.split(" ", 1)
            command = parts[0]
            filename = parts[1] if len(parts) > 1 else None

            if command == "PUSH" and filename:
                push_file(client_socket, filename)
            elif command == "LIST":
                send_command(client_socket, "LIST")
            elif command == "GET" and filename:
                get_file(client_socket, filename)
            elif command == "DELETE" and filename:
                delete_file(client_socket, filename)
            elif command == "EXIT":
                print("Disconnected from server.")
                client_socket.sendall(b"EXIT")
                client_socket.close()
                break
            elif command == "ls":
                handle_ls()
            elif command == "cd" and len(parts) > 1:
                handle_cd(parts[1])
            elif command == "help":
                print("Select an operation:\n1. PUSH <filename> - Upload a file\n2. LIST - List all files uploaded\n"
                    "3. GET <filename> - Download a file\n4. DELETE <filename> - Delete a file\n5. EXIT - Exit the program\n6. ls - View files in directory\n7. cd - Change directories")
            else:
                print("Invalid operation.")

    except KeyboardInterrupt:
        print("\nClient is shutting down gracefully...")
    except ConnectionRefusedError:
        print("\nError: Unable to connect to the server. The server may be down.\nShutting down client")
        sys.exit(1)
    except OSError as e:
        print(f"\nError: Network issue or server is unreachable.\nShutting down client")
        sys.exit(1)

if __name__ == "__main__":
    main()




