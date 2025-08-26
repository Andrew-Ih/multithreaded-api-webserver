#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <assert.h>
#include <sys/socket.h>
#include <arpa/inet.h>

#define BUFFER_SIZE 4096

// Function to create a socket and connect to the server
int create_socket(char *host, int port) {
    int sock;
    struct sockaddr_in server_addr;

    sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) {
        perror("Socket creation failed");
        exit(EXIT_FAILURE);
    }

    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(port);
    server_addr.sin_addr.s_addr = inet_addr(host);

    if (connect(sock, (struct sockaddr*)&server_addr, sizeof(server_addr)) < 0) {
        perror("Connection to server failed");
        exit(EXIT_FAILURE);
    }

    return sock;
}

// Function to send an HTTP request and receive response
void send_request(int sock, const char *request, char *response) {
    send(sock, request, strlen(request), 0);
    recv(sock, response, BUFFER_SIZE, 0);
}

// Function to extract the session ID from the login response
int extract_session_id(char *response) {
    char *session_str = strstr(response, "Set-Cookie: session=");
    if (session_str) {
        int session_id;
        sscanf(session_str, "Set-Cookie: session=%d", &session_id);
        return session_id;
    }
    return -1; // Invalid session ID
}

// Function to check if a string exists in another string
int contains(const char *haystack, const char *needle) {
    return strstr(haystack, needle) != NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 5) {
        printf("Usage: %s <host> <port> <username> <filename>\n", argv[0]);
        exit(EXIT_FAILURE);
    }

    char *host = argv[1];
    int port = atoi(argv[2]);
    char *username = argv[3];
    char *filename = argv[4];

    char request[BUFFER_SIZE], response[BUFFER_SIZE];
    int session_id;

    // **Step 1: Log in to the server**
    int sock = create_socket(host, port);
    snprintf(request, sizeof(request), 
        "POST /api/login HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Content-Length: %zu\r\n"
        "Connection: keep-alive\r\n\r\n"
        "%s", host, strlen(username), username);

    send_request(sock, request, response);
    close(sock);

    // Extract session ID from response
    session_id = extract_session_id(response);
    if (session_id == -1) {
        printf("Login failed. No valid session ID received.\n");
        exit(EXIT_FAILURE);
    }

    printf("Logged in successfully! Session ID: %d\n", session_id);

    // **Step 2: List Files Before Uploading**
    sock = create_socket(host, port);
    snprintf(request, sizeof(request), 
        "GET /api/list HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Cookie: session=%d\r\n"
        "Connection: keep-alive\r\n\r\n", host, session_id);

    send_request(sock, request, response);
    printf("Initial File List Response:\n%s\n", response);

    // Ensure file is NOT in the list before uploading
    assert(!contains(response, filename));
    close(sock);

    // **Step 3: Upload a New File**
    sock = create_socket(host, port);
    snprintf(request, sizeof(request), 
        "POST /api/push?file=%s HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Cookie: session=%d\r\n"
        "Connection: keep-alive\r\n\r\n", filename, host, session_id);

    send_request(sock, request, response);
    printf("File Upload Response:\n%s\n", response);
    close(sock);

    // **Step 4: List Files Again to Verify Upload**
    sock = create_socket(host, port);
    snprintf(request, sizeof(request), 
        "GET /api/list HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Cookie: session=%d\r\n"
        "Connection: keep-alive\r\n\r\n", host, session_id);

    send_request(sock, request, response);
    printf("Final File List Response:\n%s\n", response);

    // Assert the file is now present in the list
    assert(contains(response, filename));
    close(sock);

    // **Step 5: Test Unauthorized Access**
    sock = create_socket(host, port);
    snprintf(request, sizeof(request), 
        "GET /api/list HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Connection: keep-alive\r\n\r\n", host);

    send_request(sock, request, response);
    printf("Unauthorized Request Response:\n%s\n", response);

    // Ensure response contains 401 Unauthorized
    assert(contains(response, "401 Unauthorized"));
    close(sock);

    printf("\nSystem Test Completed Successfully!\n");
    return 0;
}