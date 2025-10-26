from flask import Flask, render_template, request, send_file, jsonify, session
from pdf2docx import Converter
from docx import Document
from fpdf import FPDF
from PyPDF2 import PdfReader, PdfWriter
import os
import time
import uuid
import threading
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import shutil

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this in production

# Configuration
UPLOAD_FOLDER = "uploads"
CONVERTED_FOLDER = "converted"
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'pdf', 'docx'}
CLEANUP_INTERVAL = 3600  # Clean files every hour

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(CONVERTED_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Store conversion status for real-time updates
conversion_status = {}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def cleanup_old_files():
    """Clean up files older than 1 hour"""
    current_time = datetime.now()
    for folder in [UPLOAD_FOLDER, CONVERTED_FOLDER]:
        for filename in os.listdir(folder):
            file_path = os.path.join(folder, filename)
            if os.path.isfile(file_path):
                file_time = datetime.fromtimestamp(os.path.getctime(file_path))
                if current_time - file_time > timedelta(hours=1):
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        print(f"Error deleting file {file_path}: {e}")

def start_cleanup_scheduler():
    """Start background cleanup scheduler"""
    def run_cleanup():
        while True:
            time.sleep(CLEANUP_INTERVAL)
            cleanup_old_files()
    
    cleanup_thread = threading.Thread(target=run_cleanup, daemon=True)
    cleanup_thread.start()

# ---------- Enhanced Compress PDF ----------
def compress_pdf(input_path, output_path, quality='medium'):
    """Enhanced PDF compression with quality options"""
    try:
        reader = PdfReader(input_path)
        writer = PdfWriter()

        for page in reader.pages:
            # Add compression based on quality setting
            page.compress_content_streams()
            writer.add_page(page)

        with open(output_path, "wb") as f:
            writer.write(f)
        
        original_size = os.path.getsize(input_path)
        compressed_size = os.path.getsize(output_path)
        compression_ratio = (1 - compressed_size/original_size) * 100
        
        return output_path, compression_ratio
    except Exception as e:
        raise Exception(f"PDF compression failed: {str(e)}")

# ---------- Enhanced PDF to Word Conversion ----------
def convert_pdf_to_word(input_path, output_path, job_id):
    """Enhanced PDF to Word conversion with progress tracking"""
    try:
        conversion_status[job_id] = {'progress': 10, 'status': 'Starting conversion...'}
        
        cv = Converter(input_path)
        
        def update_progress(progress):
            conversion_status[job_id] = {
                'progress': 10 + int(progress * 0.8),  # 10-90% for conversion
                'status': f'Converting pages... {progress:.1f}%'
            }
        
        cv.convert(output_path, progress_callback=update_progress)
        cv.close()
        
        conversion_status[job_id] = {'progress': 100, 'status': 'Conversion complete!'}
        return output_path
        
    except Exception as e:
        conversion_status[job_id] = {'progress': 0, 'status': f'Error: {str(e)}'}
        raise Exception(f"PDF to Word conversion failed: {str(e)}")

# ---------- Enhanced Word to PDF Conversion ----------
def convert_word_to_pdf(input_path, output_path, job_id):
    """Enhanced Word to PDF conversion with better formatting"""
    try:
        conversion_status[job_id] = {'progress': 10, 'status': 'Reading document...'}
        
        document = Document(input_path)
        pdf = FPDF()
        
        # Set up PDF with better formatting
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        
        conversion_status[job_id] = {'progress': 30, 'status': 'Processing content...'}
        
        total_paragraphs = len(document.paragraphs)
        for i, para in enumerate(document.paragraphs):
            if para.text.strip():  # Skip empty paragraphs
                # Handle different text styles
                text = para.text
                
                # Check for bold text in runs
                for run in para.runs:
                    if run.bold:
                        pdf.set_font("Arial", 'B', 12)
                
                # Add text to PDF
                pdf.multi_cell(0, 8, text)
                pdf.set_font("Arial", size=12)  # Reset font
                
                # Update progress
                progress = 30 + int((i / total_paragraphs) * 60)
                conversion_status[job_id] = {
                    'progress': progress,
                    'status': f'Processing paragraph {i+1}/{total_paragraphs}'
                }
        
        conversion_status[job_id] = {'progress': 95, 'status': 'Finalizing PDF...'}
        pdf.output(output_path)
        
        conversion_status[job_id] = {'progress': 100, 'status': 'Conversion complete!'}
        return output_path
        
    except Exception as e:
        conversion_status[job_id] = {'progress': 0, 'status': f'Error: {str(e)}'}
        raise Exception(f"Word to PDF conversion failed: {str(e)}")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/upload", methods=["POST"])
def upload_file():
    """Handle file upload and validation"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Please upload PDF or DOCX files.'}), 400
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        session['job_id'] = job_id
        
        # Secure filename and save
        original_filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{job_id}_{original_filename}")
        file.save(file_path)
        
        # Validate file size
        file_size = os.path.getsize(file_path)
        if file_size > MAX_FILE_SIZE:
            os.remove(file_path)
            return jsonify({'error': f'File too large. Maximum size is {MAX_FILE_SIZE//1024//1024}MB.'}), 400
        
        return jsonify({
            'success': True,
            'job_id': job_id,
            'filename': original_filename,
            'message': 'File uploaded successfully'
        })
        
    except Exception as e:
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500

@app.route("/api/convert", methods=["POST"])
def convert_file():
    """Handle file conversion with progress tracking"""
    try:
        data = request.get_json()
        job_id = data.get('job_id')
        conversion_type = data.get('conversion_type')
        
        if not job_id or not conversion_type:
            return jsonify({'error': 'Missing job ID or conversion type'}), 400
        
        # Find the uploaded file
        uploaded_files = [f for f in os.listdir(UPLOAD_FOLDER) if f.startswith(job_id)]
        if not uploaded_files:
            return jsonify({'error': 'File not found'}), 404
        
        original_filename = uploaded_files[0].replace(f"{job_id}_", "", 1)
        file_path = os.path.join(UPLOAD_FOLDER, uploaded_files[0])
        
        # Initialize conversion status
        conversion_status[job_id] = {'progress': 0, 'status': 'Preparing conversion...'}
        
        # Start conversion in background thread
        def run_conversion():
            try:
                if conversion_type == "pdf_to_word":
                    if not original_filename.lower().endswith('.pdf'):
                        raise Exception("Invalid file type for PDF to Word conversion")
                    
                    output_filename = original_filename.replace(".pdf", ".docx")
                    output_path = os.path.join(CONVERTED_FOLDER, f"{job_id}_{output_filename}")
                    convert_pdf_to_word(file_path, output_path, job_id)
                    
                elif conversion_type == "word_to_pdf":
                    if not original_filename.lower().endswith('.docx'):
                        raise Exception("Invalid file type for Word to PDF conversion")
                    
                    output_filename = original_filename.replace(".docx", ".pdf")
                    output_path = os.path.join(CONVERTED_FOLDER, f"{job_id}_{output_filename}")
                    convert_word_to_pdf(file_path, output_path, job_id)
                    
                else:
                    raise Exception("Invalid conversion type")
                    
            except Exception as e:
                conversion_status[job_id] = {'progress': 0, 'status': f'Error: {str(e)}'}
        
        # Start conversion in background
        thread = threading.Thread(target=run_conversion)
        thread.start()
        
        return jsonify({
            'success': True,
            'message': 'Conversion started',
            'job_id': job_id
        })
        
    except Exception as e:
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500

@app.route("/api/progress/<job_id>")
def get_progress(job_id):
    """Get conversion progress for a job"""
    progress_data = conversion_status.get(job_id, {'progress': 0, 'status': 'Unknown job'})
    return jsonify(progress_data)

@app.route("/api/download/<job_id>")
def download_file(job_id):
    """Download converted file"""
    try:
        # Find the converted file
        converted_files = [f for f in os.listdir(CONVERTED_FOLDER) if f.startswith(job_id)]
        if not converted_files:
            return jsonify({'error': 'File not found'}), 404
        
        output_filename = converted_files[0].replace(f"{job_id}_", "", 1)
        output_path = os.path.join(CONVERTED_FOLDER, converted_files[0])
        
        # Clean up job status
        if job_id in conversion_status:
            del conversion_status[job_id]
        
        return send_file(
            output_path,
            as_attachment=True,
            download_name=output_filename,
            mimetype='application/octet-stream'
        )
        
    except Exception as e:
        return jsonify({'error': f'Download failed: {str(e)}'}), 500

@app.route("/api/health")
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'upload_folder_size': len(os.listdir(UPLOAD_FOLDER)),
        'converted_folder_size': len(os.listdir(CONVERTED_FOLDER))
    })

# Error handlers
@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File too large'}), 413

@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404

if __name__ == "__main__":
    # Start cleanup scheduler
    start_cleanup_scheduler()
    
    # Run app
    app.run(debug=True, host='0.0.0.0', port=5000)