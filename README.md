# Multi-threaded API web server

Multi-threaded API web server implemented in Python, designed to handle concurrent client requests efficiently. The system exposes a set of APIs for file upload, download, and directory management over TCP sockets, with multi-threading ensuring responsiveness under heavy workloads. It also implements an in-memory caching layer with "Time To Live" and invalidation, optimizing repeated file access and reducing response latency.

## Part 1 API Web server and site - TreeOne-FileSharing-web client

### First start the file server
- While in the directory that contains the server code 
```
    python3 server_solution.py <server_host> <server_port>

    e.g python3 server_solution.py 127.0.0.1 8096
```

### Next start the Web server
- While in the directory that contains the web server code 
```
    python3 web_server.py <web_server_host> <server_port> <file_server_host>

    e.g python3 web_server.py 127.0.0.1 8096 127.0.0.
    
    python3 web_server.py 130.179.28.112 8095 130.179.28.111

    PLEASE CHANGE THE FILE SERVER HOST IP ADDRESS TO THE IP ADDRESS OF WHERE THE FILE SERVER IS BEING HOSTED
    - the global variable is at the top of the program

        FILESERVER_HOST = '130.179.28.128'  # FileServer address
```

### Finally start the client on a chrome browser
- depending on the where the web_server is being hosted
- If the web server is being hosted on localhost, on the browser run: 
```
    localhost:8095
```
- Else if the web server is being hosted on an aviary bird e.g cormorant, on the browser run: 
```
    http://eagle.cs.umanitoba.ca:8095/
```

## BONUS IMPLEMENTATION (Bonus V1 and V2 are fully implemented)
- Bonus V1: When logged in on the client, there is a block called "Download Statistics" and a button which displays the download statistics in a table format when clicked.

- Bonus V2: When a user downloads a file, if they attempt to download that same file within a minute, the download is done from the cache, the respective messages will be displayed on the webserver terminal like like below:
```
    owner@wifi-wpa-cw-140-193-224-253 COMP3010_A2 % python3 web_server.py 127.0.0.1 8096
    Server running on 127.0.0.1:8095
    File IMG_7855.MOV downloaded. Time taken: 1.451 seconds.
    Serving IMG_7855.MOV from cache.
```



## Part 2 System test in C

### To Run the System test, a makefile has been provided
- While in the directory that contains the system_test.c code

### First run make
```
    make 
```

### Next run this command to run the system test
```
    ./system_test <server_host> <server_port> <username> <file_name>

    e.g ./system_test 127.0.0.1 8095 Andrew rough.css 
```