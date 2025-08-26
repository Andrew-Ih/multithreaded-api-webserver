document.addEventListener("DOMContentLoaded", function () {
    const loginForm = document.getElementById("loginForm");
    const loginSection = document.getElementById("loginSection");
    const fileSection = document.getElementById("fileSection");
    const uploadSection = document.getElementById("uploadSection");
    const downloadSection = document.getElementById("downloadSection");
    const deleteSection = document.getElementById("deleteSection");
    const logoutSection = document.getElementById("logoutSection");
    const uploadButton = document.getElementById("uploadButton");
    const downloadButton = document.getElementById("downloadButton");
    const deleteButton = document.getElementById("deleteButton");
    const refreshButton = document.getElementById("refreshFiles");
    const logoutButton = document.getElementById("logoutButton");
    const fileListTable = document.getElementById("fileListTable");

    loginForm.addEventListener("submit", function (event) {
        event.preventDefault();
        const username = document.getElementById("username").value;
        login(username);
    });

    uploadButton.addEventListener("click", function () {
        uploadFile();
    });

    downloadButton.addEventListener("click", function () {
        downloadFile();
    });

    deleteButton.addEventListener("click", function () {
        deleteFile();
    });

    refreshButton.addEventListener("click", function () {
        fetchFileList();
    });

    logoutButton.addEventListener("click", function () {
        logout();
    });

    function logout(){
        loginSection.style.display = "block";
        fileSection.style.display = "none";
        uploadSection.style.display = "none";
        downloadSection.style.display = "none";
        deleteSection.style.display = "none";
        logoutSection.style.display = "none";
        alert("Successfully Logged out!!")
    }

    function login(username) {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/login", true);
        xhr.setRequestHeader("Content-Type", "text/plain");
        xhr.withCredentials = true;
        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4) {
                if (xhr.status === 200) {
                    alert("Logged in successfully!");

                    loginSection.style.display = "none";
                    fileSection.style.display = "block";
                    uploadSection.style.display = "block";
                    downloadSection.style.display = "block";
                    deleteSection.style.display = "block";
                    logoutSection.style.display = "block";

                    fetchFileList();
                } else {
                    alert("Login failed!");
                }
            }
        };
        xhr.send(username);
    }

    function uploadFile() {
        const fileInput = document.getElementById("uploadFile");
        if (fileInput.files.length === 0) {
            alert("Please select a file!");
            return;
        }
        const file = fileInput.files[0];
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `/api/push?file=${encodeURIComponent(file.name)}`, true);
        xhr.withCredentials = true;
        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4) {
                alert(xhr.status === 200 ? "File uploaded successfully!" : "Upload failed.");
                fetchFileList();
            }
        };
        xhr.send();
    }

    function deleteFile(filename = null) {
        if (!filename) {
            filename = document.getElementById("filenameDelete").value.trim(); // Get from input field
        }

        if (!filename) {
            alert("Please enter a filename.");
            return;
        }

        const xhr = new XMLHttpRequest();
        xhr.open("DELETE", `/api/delete?file=${encodeURIComponent(filename)}`, true);
        xhr.withCredentials = true;
        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4) {
                alert(xhr.status === 200 ? "File deleted successfully!" : "Deletion failed.");
                fetchFileList();
            }
        };
        xhr.send();
    }

    function downloadFile(filename = null) {
        if (!filename) {
            filename = document.getElementById("filenameDownload").value.trim(); // Get from input field
        }

        if (!filename) {
            alert("Please enter a filename.");
            return;
        }

        const xhr = new XMLHttpRequest();
        xhr.open("GET", `/api/get?file=${encodeURIComponent(filename)}`, true);
        xhr.withCredentials = true;
        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4) {
                if (xhr.status === 200) {
                    alert(xhr.status === 200 ? "File downloaded successfully!" : "Download failed.");
                    // const blob = new Blob([xhr.responseText], { type: "text/plain" });
                    // const link = document.createElement("a");
                    // link.href = URL.createObjectURL(blob);
                    // link.download = filename;
                    // document.body.appendChild(link);
                    // link.click();
                    // document.body.removeChild(link);
                    // URL.revokeObjectURL(url);
                } else {
                    alert("Download failed. File may not exist.");
                }
            }
        };
        xhr.send();
    }

    function fetchFileList() {
        const xhr = new XMLHttpRequest();
        xhr.open("GET", "/api/list", true);
        xhr.withCredentials = true;

        xhr.onreadystatechange = function () {
            if (xhr.readyState === 4) {
                if (xhr.status === 200) {
                    try {
                        const response = JSON.parse(xhr.responseText); // Parse JSON response
                        
                        if (Object.keys(response).length > 0) {
                            fileListTable.innerHTML = `
                                <table border="1">
                                    <tr>
                                        <th>Filename</th>
                                        <th>Owner</th>
                                        <th>Size (KB)</th>
                                        <th>Timestamp</th>
                                        <th>Actions</th>
                                    </tr>
                                    ${Object.entries(response).map(([filename, metadata]) => `
                                        <tr>
                                            <td>${filename}</td>
                                            <td>${metadata.owner !== null ? metadata.owner : 'Unknown'}</td>
                                            <td>${metadata.size ? (metadata.size / 1024).toFixed(2) : 'N/A'}</td>
                                            <td>${metadata.timestamp ? metadata.timestamp : 'No Timestamp'}</td>
                                            <td>
                                                <button class="actionDownloadButton" data-filename="${filename}">Download</button>
                                                <button class="actionDeleteButton" data-filename="${filename}">Delete</button>
                                            </td>
                                        </tr>
                                    `).join('')}
                                </table>
                            `;
                        } else {
                            fileListTable.innerHTML = "No files available";
                        }
                    } catch (e) {
                        fileListTable.innerHTML = "Error loading files.";
                    }
                } else {
                    fileListTable.innerHTML = "Failed to load files.";
                }
            }
        };
        xhr.send();
    }

    fileListTable.addEventListener("click", function (event) {
        if (event.target.classList.contains("actionDownloadButton")) {
            const filename = event.target.getAttribute("data-filename");
            downloadFile(filename);
        }

        if (event.target.classList.contains("actionDeleteButton")) {
            const filename = event.target.getAttribute("data-filename");
            deleteFile(filename);
        }
    });
});