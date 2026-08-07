# app.py
from flask import Flask, request, jsonify
import requests
import json
import os
import logging
import sys

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

@app.route('/')
def home():
    return jsonify({
        'message': 'Vehicle Details API',
        'status': 'running',
        'endpoints': {
            '/vehicle/<vehicle_number>': 'Get vehicle details by number',
            '/vehicle': 'POST with JSON body {"vehicle_number": "HR58-D0365"}',
            '/vehicle/bulk': 'POST with JSON body {"vehicle_numbers": ["HR58-D0365", "UP14S5400"]}'
        }
    })

@app.route('/health')
def health():
    """Health check endpoint for Vercel"""
    return jsonify({
        'status': 'healthy',
        'python_version': sys.version
    })

@app.route('/vehicle/<vehicle_number>')
def get_vehicle_details_get(vehicle_number):
    """Get vehicle details using GET request"""
    try:
        logger.info(f"GET request for vehicle: {vehicle_number}")
        return fetch_vehicle_details(vehicle_number)
    except Exception as e:
        logger.error(f"Error in GET endpoint: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'vehicle_number': vehicle_number
        }), 500

@app.route('/vehicle', methods=['POST'])
def get_vehicle_details_post():
    """Get vehicle details using POST request"""
    try:
        data = request.get_json()
        logger.info(f"POST request data: {data}")
        
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
        
        if 'vehicle_number' not in data:
            return jsonify({'error': 'vehicle_number is required'}), 400
        
        vehicle_number = data['vehicle_number']
        return fetch_vehicle_details(vehicle_number)
    except Exception as e:
        logger.error(f"Error in POST endpoint: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/vehicle/bulk', methods=['POST'])
def get_bulk_vehicle_details():
    """Get details for multiple vehicles at once"""
    try:
        data = request.get_json()
        logger.info(f"Bulk request data: {data}")
        
        if not data or 'vehicle_numbers' not in data:
            return jsonify({'error': 'vehicle_numbers array is required'}), 400
        
        vehicle_numbers = data['vehicle_numbers']
        if not isinstance(vehicle_numbers, list):
            return jsonify({'error': 'vehicle_numbers must be an array'}), 400
        
        if len(vehicle_numbers) > 10:
            return jsonify({'error': 'Maximum 10 vehicles per request'}), 400
        
        results = []
        for vehicle_number in vehicle_numbers:
            try:
                result = fetch_vehicle_details(vehicle_number)
                if hasattr(result, 'get_json'):
                    result_data = result.get_json()
                else:
                    result_data = result
                results.append({
                    'vehicle_number': vehicle_number,
                    'success': True,
                    'result': result_data
                })
            except Exception as e:
                logger.error(f"Error processing {vehicle_number}: {str(e)}")
                results.append({
                    'vehicle_number': vehicle_number,
                    'success': False,
                    'error': str(e)
                })
        
        return jsonify({
            'success': True,
            'total_vehicles': len(vehicle_numbers),
            'results': results
        })
    except Exception as e:
        logger.error(f"Error in bulk endpoint: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def fetch_vehicle_details(vehicle_number):
    """Common function to fetch vehicle details from SMC Insurance"""
    
    try:
        url = "https://www.smcinsurance.com/central/centralcall/CallReqWithHeader"
        
        # Get cookie and lead ID from environment variables or use defaults
        cookie = os.environ.get('SMC_COOKIE', "MCBC=42zSYqFc5WmtRo3n1YZ22161B%2BLSMMYbIl77FduZ7Ps%3D%3A5f2ebb468ae12832692342ce44a711c588e2a403819e670ebfc2b1a48e940724")
        lead_id = os.environ.get('SMC_LEAD_ID', "SMC0F6D28AB52616178B0F5373223323")
        
        headers = {
            "Host": "www.smcinsurance.com",
            "accept": "application/json, text/plain, */*",
            "x-lat": "",
            "x-long": "",
            "leadid": lead_id,
            "x-device": "M",
            "devicetype": "MOBILE",
            "latitude": "0",
            "longitude": "0",
            "content-type": "application/json",
            "accept-encoding": "gzip, deflate, br",
            "cookie": cookie,
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        # Updated payload structure with props array
        payload = {
            "url": "GetVaahanDetailsByVehicleNo",
            "props": [vehicle_number, "", "31144"]
        }
        
        logger.info(f"Sending request for vehicle: {vehicle_number}")
        
        # Make the request with timeout
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=30,
            verify=True
        )
        
        logger.info(f"Response status for {vehicle_number}: {response.status_code}")
        
        if response.status_code == 200:
            try:
                data = response.json()
                logger.info(f"Response data keys for {vehicle_number}: {data.keys() if isinstance(data, dict) else 'not a dict'}")
                
                # Try to extract response data
                vehicle_info = None
                
                if isinstance(data, dict):
                    if "response" in data:
                        vehicle_info = data["response"]
                    elif "data" in data:
                        vehicle_info = data["data"]
                    else:
                        vehicle_info = data
                
                if vehicle_info:
                    return jsonify({
                        'success': True,
                        'vehicle_number': vehicle_number,
                        'data': vehicle_info
                    })
                else:
                    return jsonify({
                        'success': False,
                        'message': 'No vehicle data found',
                        'vehicle_number': vehicle_number,
                        'raw_response': data
                    }), 404
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error for {vehicle_number}: {str(e)}")
                return jsonify({
                    'success': False,
                    'message': 'Invalid JSON response from API',
                    'vehicle_number': vehicle_number,
                    'raw_response': response.text[:500]
                }), 500
        else:
            return jsonify({
                'success': False,
                'message': f'API request failed with status: {response.status_code}',
                'status_code': response.status_code,
                'vehicle_number': vehicle_number,
                'response_text': response.text[:500]
            }), response.status_code
            
    except requests.exceptions.Timeout:
        logger.error(f"Timeout for vehicle: {vehicle_number}")
        return jsonify({
            'success': False,
            'message': 'Request timed out',
            'vehicle_number': vehicle_number
        }), 504
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Connection error for {vehicle_number}: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Connection error: {str(e)}',
            'vehicle_number': vehicle_number
        }), 503
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error for {vehicle_number}: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Request failed: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500
    except Exception as e:
        logger.error(f"Unexpected error for {vehicle_number}: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Unexpected error: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500

# For local development
if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000)
