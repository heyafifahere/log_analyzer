import os
import json
import requests
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434/api/chat")
MODEL_NAME = os.getenv("MODEL_NAME", "llama3.1")

# System Prompt for Debugging
SYSTEM_PROMPT = """
You are an expert Senior DevOps Engineer and Software Debugger.
Analyze the provided log snippet or stack trace.
Your goal is to identify the critical error, explain the root cause simply, and provide a concrete fix.

Return ONLY valid JSON with the following structure:
{
    "error_type": "Short name of the error (e.g., NullPointerException, Timeout)",
    "severity": "Critical, High, Medium, or Low",
    "explanation": "Clear explanation of why this happened (2-3 sentences).",
    "solution": "Step-by-step fix or code snippet. Use markdown for code blocks.",
    "confidence": "High, Medium, or Low"
}
Do not include markdown code blocks around the JSON (like ```json). Just raw JSON.
"""

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze_log():
    data = request.json
    log_text = data.get('log')

    if not log_text or len(log_text.strip()) == 0:
        return jsonify({"error": "Please paste a log snippet."}), 400

    if len(log_text) > 8000:
        log_text = log_text[:8000] + "\n... [Log truncated for analysis]"

    try:
        payload = {
            "model": MODEL_NAME,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Analyze this log:\n{log_text}"}
            ],
            "stream": False,
            "options": {"temperature": 0.1}
        }

        response = requests.post(OLLAMA_API_URL, json=payload, timeout=120)
        response.raise_for_status()
        
        ai_content = response.json().get('message', {}).get('content', '')
        
        # Save raw response for debugging
        print("=== RAW AI RESPONSE ===")
        print(ai_content)
        print("=== END RAW ===")
        
        # Clean the JSON more aggressively
        ai_content = clean_json_response(ai_content)
        
        result = json.loads(ai_content)
        
        return jsonify({
            "status": "success",
            "data": result
        })

    except json.JSONDecodeError as e:
        return jsonify({
            "status": "error", 
            "message": f"Invalid JSON: {str(e)}", 
            "raw": ai_content
        }), 502
    except requests.exceptions.Timeout:
        return jsonify({"status": "error", "message": "Analysis timed out."}), 504
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

def clean_json_response(text):
    """Extract JSON from AI response, removing markdown and extra text"""
    text = text.strip()
    
    # Remove markdown code blocks
    if text.startswith('```json'):
        text = text[7:]
    if text.startswith('```'):
        text = text[3:]
    if text.endswith('```'):
        text = text[:-3]
    
    text = text.strip()
    
    # Try to find JSON object between { and }
    start = text.find('{')
    end = text.rfind('}') + 1
    
    if start != -1 and end > start:
        text = text[start:end]
    
    return text

if __name__ == '__main__':
    app.run(debug=True, port=5000)