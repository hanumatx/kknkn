
from flask import Flask, request, jsonify
import httpx
import json
import os
from functools import lru_cache

app = Flask(__name__)

# Use a cached client for serverless environment
@lru_cache(maxsize=1)
def get_client():
    """Create and cache httpx client"""
    return httpx.Client(
        http2=True, 
        timeout=30.0,
        limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
    )

@app.route('/')
def home():
    return jsonify({
        'message': 'Vehicle Details API',
        'endpoints': {
            '/vehicle/<vehicle_number>': 'Get vehicle details by number',
            '/vehicle': 'POST with JSON body {"vehicle_number": "HR58-D0365"}',
            '/vehicle/bulk': 'POST with JSON body {"vehicle_numbers": ["HR58-D0365", "UP14S5400"]}'
        }
    })

@app.route('/vehicle/<vehicle_number>')
def get_vehicle_details_get(vehicle_number):
    """Get vehicle details using GET request"""
    return fetch_vehicle_details(vehicle_number)

@app.route('/vehicle', methods=['POST'])
def get_vehicle_details_post():
    """Get vehicle details using POST request"""
    try:
        data = request.get_json()
        
        if not data or 'vehicle_number' not in data:
            return jsonify({'error': 'vehicle_number is required'}), 400
        
        vehicle_number = data['vehicle_number']
        return fetch_vehicle_details(vehicle_number)
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/vehicle/bulk', methods=['POST'])
def get_bulk_vehicle_details():
    """Get details for multiple vehicles at once"""
    try:
        data = request.get_json()
        
        if not data or 'vehicle_numbers' not in data:
            return jsonify({'error': 'vehicle_numbers array is required'}), 400
        
        vehicle_numbers = data['vehicle_numbers']
        if not isinstance(vehicle_numbers, list):
            return jsonify({'error': 'vehicle_numbers must be an array'}), 400
        
        # Process vehicles one by one with error handling
        results = []
        for vehicle_number in vehicle_numbers:
            try:
                result = fetch_vehicle_details(vehicle_number)
                # Parse the response if it's a Flask Response object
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
            "host": "www.smcinsurance.com",
            "accept": "application/json, text/plain, */*",
            "x-lat": "",
            "x-long": "",
            "leadid": lead_id,
            "x-device": "M",
            "devicetype": "MOBILE",
            "latitude": "0",
            "longitude": "0",
            "content-type": "application/json",
            "accept-encoding": "gzip",
            "cookie": cookie,
            "user-agent": "okhttp/4.9.2"
        }
        
        # Updated payload structure with props array
        payload = {
            "url": "GetVaahanDetailsByVehicleNo",
            "props": [vehicle_number, "", "31144"]
        }
        
        # Get cached client
        client = get_client()
        
        # Make the request
        response = client.post(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            data = response.json()
            
            # Try to extract response data
            vehicle_info = None
            
            if "response" in data:
                vehicle_info = data["response"]
            elif "data" in data:
                vehicle_info = data["data"]
            else:
                vehicle_info = data
            
            if vehicle_info:
                # Format the response nicely
                formatted_response = {}
                
                if isinstance(vehicle_info, dict):
                    for key, value in vehicle_info.items():
                        if isinstance(value, dict):
                            formatted_response[key] = value
                        else:
                            formatted_response[key] = value
                    
                    return jsonify({
                        'success': True,
                        'vehicle_number': vehicle_number,
                        'data': formatted_response
                    })
                else:
                    return jsonify({
                        'success': True,
                        'vehicle_number': vehicle_number,
                        'data': vehicle_info
                    })
            else:
                return jsonify({
                    'success': False,
                    'message': 'No vehicle data found',
                    'vehicle_number': vehicle_number
                }), 404
        else:
            return jsonify({
                'success': False,
                'message': f'API request failed with status: {response.status_code}',
                'status_code': response.status_code,
                'vehicle_number': vehicle_number
            }), response.status_code
            
    except httpx.TimeoutException:
        return jsonify({
            'success': False,
            'message': 'Request timed out',
            'vehicle_number': vehicle_number
        }), 504
    except httpx.HTTPError as e:
        return jsonify({
            'success': False,
            'message': f'HTTP error occurred: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Request failed: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500

# For local development
if __name__ == '__main__':
    app.run(debug=True, port=5000)
