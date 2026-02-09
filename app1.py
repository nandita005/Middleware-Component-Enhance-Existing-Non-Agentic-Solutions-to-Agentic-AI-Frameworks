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
from agents.llm_report_agent import generate_llm_report 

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
@app.route("/api/report", methods=["POST"])
def get_dynamic_report():
    try:
        data = request.json
        report_type = data.get("type")
        payload = data.get("payload", {})

        app.logger.info(f"[REPORT] Generating LLM report for: {report_type}")

        html_report = generate_llm_report(report_type, payload)

        return jsonify({"success": True, "report": html_report})
    except Exception as e:
        app.logger.error(f"[REPORT] ERROR: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
# Health check endpoint
@app.route('/api/health', methods=['GET'])
def health():
    api_key = os.getenv('GEMINI_API_KEY')
    return jsonify({
        'status': 'ok',
        'api_key_loaded': bool(api_key),
        'message': 'Backend running with Gemini AI'
    })

# STAGE 1: Document Parsing
@app.route('/api/analyze/parse', methods=['POST'])
def parse():
    try:
        data = request.json
        documents = data.get('documents', [])
        
        app.logger.info(f"[PARSE] Received {len(documents)} documents")
        
        # Call the parsing agent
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
        
        # Call the knowledge agent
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
        
        # Call the pattern agent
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
        
        # Call the mapping agent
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
        
        # Call the simulation agent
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
        
        # Call the roadmap agent
        result = generate_roadmap(framework, simulation)
        
        app.logger.info(f"[ROADMAP] Success")
        
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        app.logger.error(f"[ROADMAP] ERROR: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# STAGE 7: Generate Complete Report (NEW - LLM-powered dynamic report generation)
@app.route('/api/analyze/generate-report', methods=['POST'])
def generate_report():
    """
    Generate complete report with comparison, simulation, metrics, roadmap, and risks.
    Uses LLM to dynamically create recommendations based on actual document analysis.
    
    This replaces the static generateResults() function from the frontend.
    All report sections are now AI-generated based on real document content.
    """
    try:
        data = request.json
        analysis = data.get('analysis', {})
        patterns = data.get('patterns', {})
        framework = data.get('framework', {})
        simulation = data.get('simulation', {})
        document_count = data.get('documentCount', 0)
        
        app.logger.info(f"[GENERATE-REPORT] Creating comprehensive AI-powered report for {document_count} documents")
        
        # Validate required data
        if not analysis or not patterns or not framework:
            return jsonify({
                'success': False, 
                'error': 'Missing required analysis data. Please complete previous stages first.'
            }), 400
        
        # Call the report generator with LLM
        result = generate_complete_report(
            analysis=analysis,
            patterns=patterns,
            framework=framework,
            simulation=simulation,
            document_count=document_count
        )
        
        app.logger.info(f"[GENERATE-REPORT] Report generated successfully with {len(result)} sections")
        
        return jsonify({
            'success': True, 
            'data': result,
            'message': 'AI-powered report generated successfully'
        })
        
    except ValueError as ve:
        app.logger.error(f"[GENERATE-REPORT] Validation Error: {ve}")
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        app.logger.error(f"[GENERATE-REPORT] ERROR: {e}", exc_info=True)
        return jsonify({
            'success': False, 
            'error': f'Failed to generate report: {str(e)}'
        }), 500

# Serve frontend
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    root_dir = os.path.dirname(os.path.abspath(__file__))

    if path == "" or path == "index.html":
        return send_from_directory(root_dir, "index.html")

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
    print("\n📋 Available Endpoints:")
    print("   POST /api/analyze/parse          - Stage 1: Parse documents")
    print("   POST /api/analyze/content        - Stage 2: Analyze content")
    print("   POST /api/analyze/patterns       - Stage 3: Recognize patterns")
    print("   POST /api/analyze/framework      - Stage 4: Map to framework")
    print("   POST /api/analyze/simulate       - Stage 5: Simulate agents")
    print("   POST /api/analyze/roadmap        - Stage 6: Generate roadmap")
    print("   POST /api/analyze/generate-report - Stage 7: AI-powered report (NEW)")
    print("="*60 + "\n")
    
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)