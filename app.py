# app.py
from flask import Flask, request, jsonify
import requests
import json
import os

app = Flask(__name__)

@app.route('/')
def home():
    return jsonify({
        'message': 'Vehicle Details API',
        'endpoints': {
            '/vehicle/<vehicle_number>': 'Get vehicle details by number',
            '/vehicle': 'POST with JSON body {"vehicle_number": "UP14S5400"}'
        }
    })

@app.route('/vehicle/<vehicle_number>')
def get_vehicle_details_get(vehicle_number):
    """Get vehicle details using GET request"""
    return fetch_vehicle_details(vehicle_number)

@app.route('/vehicle', methods=['POST'])
def get_vehicle_details_post():
    """Get vehicle details using POST request"""
    data = request.get_json()
    
    if not data or 'vehicle_number' not in data:
        return jsonify({'error': 'vehicle_number is required'}), 400
    
    vehicle_number = data['vehicle_number']
    return fetch_vehicle_details(vehicle_number)

def fetch_vehicle_details(vehicle_number):
    """Common function to fetch vehicle details from SMC Insurance"""
    
    url = "https://www.smcinsurance.com/central/centralcall/CallReqWithHeader"
    
    headers = {
        "Host": "www.smcinsurance.com",
        "Sec-Ch-Ua-Platform": "Android",
        "User-Agent": "Mozilla/5.0 (Linux; Android 9; Infinix X650C Build/PPR1.180610.011) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.7204.179 Mobile Safari/537.36",
        "Sec-Ch-Ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Android WebView";v="138"',
        "Content-Type": "application/json",
        "Sec-Ch-Ua-Mobile": "?1",
        "Accept": "*/*",
        "Origin": "https://www.smcinsurance.com",
        "X-Requested-With": "mark.via.gp",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "Referer": "https://www.smcinsurance.com/motor-insurance/two-wheeler-insurance",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "en-US,en;q=0.9",
        "Cookie": os.environ.get('SMC_COOKIE', "MCBC=QbfuAohnL%2FZYUQdGuIfxo4SZZwM0UwJs8PTw2NU7YEU%3D%3A9e654d8c76b15003c46ccc1844de8ad9bbf0b99a33d2088ab53f778436bcf142"),
        "Priority": "u=1, i"
    }
    
    payload = {
        "URL": "GetVaahanDetailsByVehicleNo",
        "Props": [vehicle_number],
        "Token": ""
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, verify=True, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            
            if "response" in data and data["response"]:
                vehicle_info = data["response"]
                
                # Format the response nicely
                formatted_response = {}
                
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
            
    except requests.exceptions.Timeout:
        return jsonify({
            'success': False,
            'message': 'Request timed out',
            'vehicle_number': vehicle_number
        }), 504
    except requests.exceptions.RequestException as e:
        return jsonify({
            'success': False,
            'message': f'Request failed: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500

# For local development
if __name__ == '__main__':
    app.run(debug=True, port=5000)
