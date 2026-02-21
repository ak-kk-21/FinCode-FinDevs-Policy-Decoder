let currentFolder = "";

async function loadFolders() {
    const response = await fetch('/api/folders');
    const folders = await response.json();
    const list = document.getElementById('folder-list');
    list.innerHTML = "";
    folders.forEach(folder => {
        const div = document.createElement('div');
        div.className = `folder-item ${currentFolder === folder ? 'active' : ''}`;
        div.innerText = folder;
        div.onclick = () => selectFolder(folder);
        list.appendChild(div);
    });
}

function selectFolder(folder) {
    currentFolder = folder;
    document.getElementById('current-folder-title').innerText = folder;
    document.getElementById('upload-section').style.display = 'block';
    document.getElementById('audit-result').style.display = 'none';
    loadFolders();
}

async function createNewFolder() {
    const name = prompt("Enter Name for the Knowledge Base (e.g., 'Mom's Health Policy'):");
    if (name) {
        const response = await fetch('/api/folders', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        });
        const result = await response.json();
        if (result.error) {
            alert(`Error: ${result.error}`);
        } else {
            console.log(result.message);
            loadFolders();
        }
    }
}

async function handleFileUpload() {
    console.log("handleFileUpload triggered");
    const fileInput = document.getElementById('file-upload');
    if (!fileInput.files[0]) {
        console.log("No file selected");
        return;
    }

    console.log("Selected file:", fileInput.files[0].name);
    console.log("Current folder:", currentFolder);

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    formData.append('folder', currentFolder);

    appendMessage('bot', `Indexing policy '${fileInput.files[0].name}'... This might take a minute.`);

    try {
        console.log("Sending fetch request to /api/upload");
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        console.log("Fetch response status:", response.status);
        const result = await response.json();

        if (result.error) {
            console.error("Upload error from server:", result.error);
            appendMessage('bot', `Error: ${result.error}`);
        } else {
            console.log("Upload success:", result.message);
            appendMessage('bot', `Success: ${result.message}`);
        }
    } catch (err) {
        console.error("Fetch failed:", err);
        appendMessage('bot', `Network Error: ${err.message}. Check browser console.`);
    } finally {
        // Clear the input so selecting the same file again triggers onchange
        fileInput.value = "";
    }
}

async function runQuickAudit() {
    if (!currentFolder) return;

    document.getElementById('audit-text').innerText = "Running audit...";
    document.getElementById('audit-result').style.display = 'block';

    const response = await fetch('/api/audit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder: currentFolder })
    });
    const result = await response.json();

    if (result.error) {
        document.getElementById('audit-text').innerText = `Error: ${result.error}`;
    } else {
        document.getElementById('audit-text').innerText = result.audit;
    }
}

async function sendMessage() {
    const input = document.getElementById('user-input');
    const query = input.value;
    if (!query || !currentFolder) return;

    appendMessage('user', query);
    input.value = "";

    const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder: currentFolder, query })
    });
    const result = await response.json();

    if (result.error) {
        appendMessage('bot', `Error: ${result.error}`);
    } else {
        appendMessage('bot', result.response);
    }
}

function appendMessage(sender, text) {
    const history = document.getElementById('chat-history');
    const div = document.createElement('div');
    div.className = `message message-${sender}`;

    if (sender === 'bot') {
        div.innerHTML = `<span class="bot-tag">Claim & Policy Advocate</span>${text.replace(/\n/g, '<br>')}`;
    } else {
        div.innerText = text;
    }

    history.appendChild(div);
    history.scrollTop = history.scrollHeight;
}

// Initial load
loadFolders();
