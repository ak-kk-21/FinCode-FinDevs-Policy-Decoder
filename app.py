from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import os
from rag_logic import add_document_to_collection, query_collection, get_ollama_response, get_quick_audit, client, normalize_collection_name

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/folders', methods=['GET'])
def list_folders():
    collections = client.list_collections()
    return jsonify([c.name for c in collections])

@app.route('/api/folders', methods=['POST'])
def create_folder():
    data = request.json
    folder_name = data.get('name')
    if not folder_name:
        return jsonify({"error": "Folder name is required"}), 400
    
    normalized_name = normalize_collection_name(folder_name)
    try:
        client.get_or_create_collection(name=normalized_name)
        return jsonify({"message": f"Folder '{folder_name}' created as '{normalized_name}'"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    folder_name = request.form.get('folder')
    
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if file and folder_name:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(file_path)
        
        # Process and ingest
        try:
            normalized_name = normalize_collection_name(folder_name)
            add_document_to_collection(normalized_name, file_path)
            return jsonify({"message": f"File '{file.filename}' uploaded and indexed in '{folder_name}'"})
        except Exception as e:
            print(f"Upload error: {e}")
            return jsonify({"error": str(e)}), 500
            
    return jsonify({"error": "Missing file or folder"}), 400

@app.route('/api/query', methods=['POST'])
def query():
    data = request.json
    folder_name = data.get('folder')
    query_text = data.get('query')
    
    if not folder_name or not query_text:
        return jsonify({"error": "Missing folder or query"}), 400
        
    try:
        normalized_name = normalize_collection_name(folder_name)
        context_chunks = query_collection(normalized_name, query_text)
        context = "\n".join(context_chunks)
        response = get_ollama_response(query_text, context)
        return jsonify({"response": response})
    except Exception as e:
        print(f"Query error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/audit', methods=['POST'])
def audit():
    data = request.json
    folder_name = data.get('folder')
    
    if not folder_name:
        return jsonify({"error": "Folder name is required"}), 400
        
    try:
        normalized_name = normalize_collection_name(folder_name)
        audit_result = get_quick_audit(normalized_name)
        return jsonify({"audit": audit_result})
    except Exception as e:
        print(f"Audit error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
