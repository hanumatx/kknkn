# app.py
from flask import Flask, request, jsonify
import requests
import json
import os
import logging
import sys
import re

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Shared SMC request configuration (updated 29.08.2026)
# ---------------------------------------------------------------------------
SMC_URL = "https://www.smcinsurance.com/central/centralcall/CallReqWithHeader"

SMC_HEADERS = {
    'User-Agent': "okhttp/4.9.2",
    'Accept': "application/json, text/plain, */*",
    'Accept-Encoding': "gzip",
    'Content-Type': "application/json",
    'x-lat': "",
    'x-long': "",
    'leadid': "SMC0F6D28AB52616178B0F5373223323",
    'x-device': "M",
    'devicetype': "MOBILE",
    'latitude': "0",
    'longitude': "0",
    'Cookie': "MCBC=PjoPyKayk2j5znBxuPUZTE%2BRZHlOb3VU%2BqZQbJZeRj4%3D%3Ae6e3dcfab217b53e808473a144344b6ba94af761018132d5821d6b6e6e52fe9a"
}


def smc_payload(vehicle_number):
    """Build the SMC payload for a given vehicle number."""
    return {
        "url": "GetVaahanDetailsByVehicleNo",
        "props": [vehicle_number, "", "31144"]
    }


@app.route('/')
def home():
    return jsonify({
        'message': 'Vehicle Details API',
        'status': 'running',
        'version': '2.1',
        'endpoints': {
            '/vehicle/<vehicle_number>': 'GET - Get vehicle details by number',
            '/vehicle': 'POST - Get vehicle details with JSON body {"vehicle_number": "UP42-AL8182"}',
            '/vehicle/bulk': 'POST - Get bulk vehicle details with {"vehicle_numbers": ["UP42-AL8182", "UP65LT1120"]}',
            '/vehicle/smc': 'POST - Get vehicle details from SMC Insurance API',
            '/health': 'Health check endpoint'
        },
        'example': {
            'get': 'https://your-domain.vercel.app/vehicle/UP42-AL8182',
            'post': 'curl -X POST https://your-domain.vercel.app/vehicle -H "Content-Type: application/json" -d \'{"vehicle_number": "UP42-AL8182"}\'',
            'smc': 'curl -X POST https://your-domain.vercel.app/vehicle/smc -H "Content-Type: application/json" -d \'{"vehicle_number": "UP42-AL8182"}\''
        }
    })


@app.route('/health')
def health():
    """Health check endpoint for Vercel"""
    return jsonify({
        'status': 'healthy',
        'python_version': sys.version,
        'api_version': '2.1',
        'last_updated': '29.08.2026'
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


@app.route('/vehicle/smc', methods=['POST', 'GET'])
def get_smc_vehicle_details():
    """
    SMC Insurance specific endpoint with exact headers and payload.
    POST: /vehicle/smc with {"vehicle_number": "UP42-AL8182"}
    GET:  /vehicle/smc?vehicle_number=UP42-AL8182
    """
    try:
        vehicle_number = None

        if request.method == 'POST':
            data = request.get_json()
            if data and 'vehicle_number' in data:
                vehicle_number = data['vehicle_number']
        else:  # GET
            vehicle_number = request.args.get('vehicle_number')

        if not vehicle_number:
            return jsonify({
                'success': False,
                'error': 'vehicle_number is required. Provide in POST body or GET query parameter'
            }), 400

        logger.info(f"SMC API request for vehicle: {vehicle_number}")

        payload = smc_payload(vehicle_number)
        logger.info(f"SMC payload: {payload}")

        response = requests.post(
            SMC_URL,
            data=json.dumps(payload),
            headers=SMC_HEADERS,
            timeout=30,
            verify=True
        )

        logger.info(f"SMC response status: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                return jsonify({
                    'success': True,
                    'vehicle_number': vehicle_number,
                    'source': 'SMC Insurance',
                    'timestamp': '2026-08-29',
                    'data': data
                }), 200
            except json.JSONDecodeError as e:
                logger.error(f"SMC JSON decode error: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': 'Invalid JSON response from SMC API',
                    'vehicle_number': vehicle_number,
                    'raw_response': response.text[:500]
                }), 500
        else:
            return jsonify({
                'success': False,
                'error': f'SMC API returned status {response.status_code}',
                'vehicle_number': vehicle_number,
                'response_text': response.text[:500]
            }), response.status_code

    except requests.exceptions.Timeout:
        logger.error(f"SMC timeout for vehicle: {vehicle_number}")
        return jsonify({
            'success': False,
            'error': 'SMC API request timed out',
            'vehicle_number': vehicle_number
        }), 504
    except requests.exceptions.RequestException as e:
        logger.error(f"SMC request error: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'SMC API request failed: {str(e)}',
            'vehicle_number': vehicle_number
        }), 500
    except Exception as e:
        logger.error(f"SMC unexpected error: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'Unexpected error: {str(e)}',
            'vehicle_number': vehicle_number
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
                result = fetch_smc_vehicle_details(vehicle_number)
                results.append(result)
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
            'source': 'SMC Insurance',
            'results': results
        })
    except Exception as e:
        logger.error(f"Error in bulk endpoint: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def fetch_smc_vehicle_details(vehicle_number):
    """
    Fetch vehicle details from SMC Insurance API.
    Returns a formatted result dictionary (non-Flask response).
    """
    try:
        payload = smc_payload(vehicle_number)

        response = requests.post(
            SMC_URL,
            data=json.dumps(payload),
            headers=SMC_HEADERS,
            timeout=30,
            verify=True
        )

        if response.status_code == 200:
            try:
                data = response.json()
                return {
                    'vehicle_number': vehicle_number,
                    'success': True,
                    'data': data,
                    'source': 'SMC Insurance'
                }
            except json.JSONDecodeError:
                return {
                    'vehicle_number': vehicle_number,
                    'success': False,
                    'error': 'Invalid JSON response from SMC API'
                }
        else:
            return {
                'vehicle_number': vehicle_number,
                'success': False,
                'error': f'SMC API returned status {response.status_code}'
            }

    except Exception as e:
        return {
            'vehicle_number': vehicle_number,
            'success': False,
            'error': str(e)
        }


def fetch_vehicle_details(vehicle_number):
    """
    Common function to fetch vehicle details from SMC Insurance.
    Returns a Flask JSON response.
    """
    try:
        payload = smc_payload(vehicle_number)

        logger.info(f"Sending request for vehicle: {vehicle_number}")
        logger.info(f"Headers: {SMC_HEADERS}")
        logger.info(f"Payload: {payload}")

        response = requests.post(
            SMC_URL,
            data=json.dumps(payload),
            headers=SMC_HEADERS,
            timeout=30,
            verify=True
        )

        logger.info(f"Response status for {vehicle_number}: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                logger.info(f"Response data for {vehicle_number}: {json.dumps(data, indent=2)[:500]}")

                return jsonify({
                    'success': True,
                    'vehicle_number': vehicle_number,
                    'source': 'SMC Insurance',
                    'timestamp': '2026-08-29',
                    'data': data
                })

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
