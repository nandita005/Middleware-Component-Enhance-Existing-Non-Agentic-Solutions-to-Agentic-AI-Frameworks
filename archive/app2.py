# app.py
import os
import io
import json
import logging
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
import PyPDF2
from dotenv import load_dotenv

# Import your agents
from agents.parsing_agent import parse_documents
from agents.knowledge_agent import analyze_content
from agents.pattern_agent import recognize_patterns
from agents.mapping_agent import map_to_framework
from agents.simulation_agent import simulate_agents
from agents.roadmap_agent import generate_roadmap

load_dotenv()

# Configuration
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {"pdf", "txt", "png", "jpg", "jpeg", "gif", "webp"}
MAX_BYTES = 200 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=BASE_DIR, template_folder=BASE_DIR)
CORS(app)  # Enable CORS for frontend

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_BYTES

logging.basicConfig(level=logging.INFO)


# PDF Extraction
def extract_text_from_pdf_bytes(b: bytes) -> str:
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(b))
        pages = []
        for p in reader.pages:
            try:
                pages.append(p.extract_text() or "")
            except Exception:
                pages.append("")
        return "\n\n".join(pages).strip()
    except Exception:
        app.logger.exception("PDF extraction error")
        return ""


# Health check endpoint
@app.route('/api/health', methods=['GET'])
def health():
    api_key = os.getenv('GEMINI_API_KEY')
    return jsonify({
        'status': 'ok',
        'api_key_loaded': bool(api_key),
        'message': 'Backend running with Gemini AI'
    })


# ---------------------------------------------------------
# 🔥 MISSING ENDPOINT ADDED HERE
# ---------------------------------------------------------
@app.route('/api/report', methods=['POST'])
def generate_report():
    """
    This is the endpoint your frontend calls for all dynamic LLM report tabs.
    It receives {section, documents} and must return {success, report}
    """
    try:
        data = request.json
        section = data.get("section", "unknown")
        documents = data.get("documents", [])

        # You can connect to LLM here. For now generate dummy text:
        html = f"""
        <h2>{section.replace('_',' ').title()} Report</h2>
        <p>Documents received: {len(documents)}</p>
        <p>This is sample LLM output for the <strong>{section}</strong> section.</p>
        """

        return jsonify({"success": True, "report": html})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
# ---------------------------------------------------------


# STAGE 1: Document Parsing
@app.route('/api/analyze/parse', methods=['POST'])
def parse():
    try:
        data = request.json
        documents = data.get('documents', [])

        app.logger.info(f"[PARSE] Received {len(documents)} documents")

        result = parse_documents(documents)

        app.logger.info(f"[PARSE] Success: {result}")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[PARSE] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# STAGE 2: Content Analysis
@app.route('/api/analyze/content', methods=['POST'])
def content():
    try:
        data = request.json
        documents = data.get('documents', [])

        app.logger.info(f"[CONTENT] Analyzing {len(documents)} documents")

        result = analyze_content(documents)

        app.logger.info(f"[CONTENT] Success")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[CONTENT] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# STAGE 3: Pattern Recognition
@app.route('/api/analyze/patterns', methods=['POST'])
def patterns():
    try:
        data = request.json
        analysis = data.get('analysis', {})

        app.logger.info(f"[PATTERNS] Detecting patterns")

        result = recognize_patterns(analysis)

        app.logger.info(f"[PATTERNS] Success")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[PATTERNS] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# STAGE 4: Framework Mapping
@app.route('/api/analyze/framework', methods=['POST'])
def framework():
    try:
        data = request.json
        patterns = data.get('patterns', {})
        analysis = data.get('analysis', {})

        app.logger.info(f"[FRAMEWORK] Mapping to agent framework")

        result = map_to_framework(patterns, analysis)

        app.logger.info(f"[FRAMEWORK] Success")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[FRAMEWORK] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# STAGE 5: Agent Simulation
@app.route('/api/analyze/simulate', methods=['POST'])
def simulate():
    try:
        data = request.json
        framework = data.get('framework', {})
        document_count = data.get('documentCount', 0)

        app.logger.info(f"[SIMULATE] Running simulation for {document_count} documents")

        result = simulate_agents(framework, document_count)

        app.logger.info(f"[SIMULATE] Success")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[SIMULATE] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# STAGE 6: Roadmap Generation
@app.route('/api/analyze/roadmap', methods=['POST'])
def roadmap():
    try:
        data = request.json
        framework = data.get('framework', {})
        simulation = data.get('simulation', {})

        app.logger.info(f"[ROADMAP] Generating implementation roadmap")

        result = generate_roadmap(framework, simulation)

        app.logger.info(f"[ROADMAP] Success")

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[ROADMAP] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# Serve frontend
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    root_dir = os.path.dirname(os.path.abspath(__file__))

    if path == "" or path == "index3.html":
        return send_from_directory(root_dir, "index3.html")

    full_path = os.path.join(root_dir, path)
    if os.path.exists(full_path):
        return send_from_directory(root_dir, path)

    return ("Not Found", 404)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🚀 AGENTIC TRANSFORMATION BACKEND STARTING")
    print("="*60)

    api_key = os.getenv('GEMINI_API_KEY')
    if api_key:
        print(f"✅ Gemini API Key loaded: {api_key[:15]}...")
    else:
        print("❌ WARNING: NO GEMINI API KEY FOUND!")
        print("   Add GEMINI_API_KEY=your_key to backend/.env file")

    print(f"📡 Server running on: http://localhost:5000")
    print(f"🎨 Frontend: http://localhost:5000/")
    print(f"🔧 Health check: http://localhost:5000/api/health")
    print("="*60 + "\n")

    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
