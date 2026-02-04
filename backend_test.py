import requests
import sys
from datetime import datetime
import json

class ColoradoForecastAPITester:
    def __init__(self, base_url="https://alpineforecast.preview.emergentagent.com"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.expected_regions = ["front_range", "central_mountains", "san_juan", "sangre_de_cristo"]
        self.expected_altitudes = [9000, 12000, 15000, 18000]

    def run_test(self, name, method, endpoint, expected_status, data=None, validate_func=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)

            print(f"   Status Code: {response.status_code}")
            
            success = response.status_code == expected_status
            response_data = {}
            
            if success:
                try:
                    response_data = response.json()
                    print(f"   Response received: {len(str(response_data))} characters")
                    
                    # Run custom validation if provided
                    if validate_func:
                        validation_result = validate_func(response_data)
                        if not validation_result:
                            success = False
                            print(f"   ❌ Validation failed")
                        else:
                            print(f"   ✅ Validation passed")
                    
                except Exception as e:
                    print(f"   ⚠️  JSON parsing error: {e}")
                    success = False
            
            if success:
                self.tests_passed += 1
                print(f"✅ {name} - PASSED")
            else:
                print(f"❌ {name} - FAILED (Expected {expected_status}, got {response.status_code})")
                if response.text:
                    print(f"   Error response: {response.text[:200]}...")

            return success, response_data

        except Exception as e:
            print(f"❌ {name} - FAILED with error: {str(e)}")
            return False, {}

    def validate_regions_response(self, data):
        """Validate regions API response"""
        if 'regions' not in data:
            print("   Missing 'regions' key")
            return False
        
        regions = data['regions']
        if not isinstance(regions, list):
            print("   'regions' is not a list")
            return False
        
        if len(regions) != 4:
            print(f"   Expected 4 regions, got {len(regions)}")
            return False
        
        region_ids = [r.get('id') for r in regions]
        for expected_id in self.expected_regions:
            if expected_id not in region_ids:
                print(f"   Missing expected region: {expected_id}")
                return False
        
        # Check required fields for each region
        for region in regions:
            required_fields = ['id', 'name', 'description', 'elevation_ft', 'lat', 'lon']
            for field in required_fields:
                if field not in region:
                    print(f"   Region {region.get('id', 'unknown')} missing field: {field}")
                    return False
        
        print(f"   Found all 4 expected regions: {region_ids}")
        return True

    def validate_forecast_response(self, data, region_id):
        """Validate forecast API response"""
        required_fields = ['region_id', 'region_name', 'forecasts', 'last_updated']
        for field in required_fields:
            if field not in data:
                print(f"   Missing required field: {field}")
                return False
        
        if data['region_id'] != region_id:
            print(f"   Region ID mismatch: expected {region_id}, got {data['region_id']}")
            return False
        
        forecasts = data['forecasts']
        if not isinstance(forecasts, list):
            print("   'forecasts' is not a list")
            return False
        
        if len(forecasts) != 5:
            print(f"   Expected 5 days of forecasts, got {len(forecasts)}")
            return False
        
        # Validate each day's forecast
        for i, day in enumerate(forecasts):
            day_fields = ['date', 'day_name', 'status', 'winds', 'max_wind_speed']
            for field in day_fields:
                if field not in day:
                    print(f"   Day {i} missing field: {field}")
                    return False
            
            # Check status values
            if day['status'] not in ['safe', 'caution', 'danger']:
                print(f"   Day {i} invalid status: {day['status']}")
                return False
            
            # Check winds aloft data
            winds = day['winds']
            if not isinstance(winds, list):
                print(f"   Day {i} winds is not a list")
                return False
            
            if len(winds) != 4:
                print(f"   Day {i} expected 4 altitude levels, got {len(winds)}")
                return False
            
            # Check altitude levels
            wind_altitudes = [w.get('altitude_ft') for w in winds]
            for expected_alt in self.expected_altitudes:
                if expected_alt not in wind_altitudes:
                    print(f"   Day {i} missing altitude: {expected_alt}")
                    return False
            
            # Check wind data fields
            for wind in winds:
                wind_fields = ['altitude_ft', 'wind_speed_kts', 'wind_direction_deg']
                for field in wind_fields:
                    if field not in wind:
                        print(f"   Day {i} wind data missing field: {field}")
                        return False
        
        print(f"   Forecast validation passed for {region_id}")
        return True

    def validate_all_forecasts_response(self, data):
        """Validate all forecasts API response"""
        if 'regions' not in data:
            print("   Missing 'regions' key")
            return False
        
        if 'generated_at' not in data:
            print("   Missing 'generated_at' key")
            return False
        
        regions = data['regions']
        if len(regions) != 4:
            print(f"   Expected 4 regions, got {len(regions)}")
            return False
        
        for region_id in self.expected_regions:
            if region_id not in regions:
                print(f"   Missing region: {region_id}")
                return False
            
            # Validate each region's forecast
            if not self.validate_forecast_response(regions[region_id], region_id):
                return False
        
        print("   All forecasts validation passed")
        return True

    def validate_thresholds_response(self, data):
        """Validate thresholds API response"""
        required_fields = ['thresholds', 'altitude_levels', 'description']
        for field in required_fields:
            if field not in data:
                print(f"   Missing field: {field}")
                return False
        
        thresholds = data['thresholds']
        if not all(status in thresholds for status in ['safe', 'caution', 'danger']):
            print("   Missing threshold status levels")
            return False
        
        altitude_levels = data['altitude_levels']
        if altitude_levels != self.expected_altitudes:
            print(f"   Altitude levels mismatch: expected {self.expected_altitudes}, got {altitude_levels}")
            return False
        
        print("   Thresholds validation passed")
        return True

    def test_api_root(self):
        """Test API root endpoint"""
        return self.run_test(
            "API Root",
            "GET",
            "api/",
            200
        )

    def test_regions_endpoint(self):
        """Test regions endpoint"""
        return self.run_test(
            "Regions Endpoint",
            "GET",
            "api/regions",
            200,
            validate_func=self.validate_regions_response
        )

    def test_individual_region_forecasts(self):
        """Test individual region forecast endpoints"""
        results = []
        for region_id in self.expected_regions:
            success, data = self.run_test(
                f"Forecast for {region_id}",
                "GET",
                f"api/forecast/{region_id}",
                200,
                validate_func=lambda data, rid=region_id: self.validate_forecast_response(data, rid)
            )
            results.append(success)
        return all(results)

    def test_all_forecasts_endpoint(self):
        """Test all forecasts endpoint"""
        return self.run_test(
            "All Forecasts Endpoint",
            "GET",
            "api/forecast",
            200,
            validate_func=self.validate_all_forecasts_response
        )

    def test_thresholds_endpoint(self):
        """Test thresholds endpoint"""
        return self.run_test(
            "Thresholds Endpoint",
            "GET",
            "api/thresholds",
            200,
            validate_func=self.validate_thresholds_response
        )

    def test_invalid_region(self):
        """Test invalid region handling"""
        return self.run_test(
            "Invalid Region (404 Expected)",
            "GET",
            "api/forecast/invalid_region",
            404
        )

def main():
    print("🏔️  Colorado Mountain Flying Forecast API Test Suite")
    print("=" * 60)
    
    tester = ColoradoForecastAPITester()
    
    # Run all tests
    tests = [
        tester.test_api_root,
        tester.test_regions_endpoint,
        tester.test_individual_region_forecasts,
        tester.test_all_forecasts_endpoint,
        tester.test_thresholds_endpoint,
        tester.test_invalid_region
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"❌ Test failed with exception: {e}")
            tester.tests_run += 1
    
    # Print final results
    print("\n" + "=" * 60)
    print(f"📊 FINAL RESULTS")
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run*100):.1f}%")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 ALL TESTS PASSED!")
        return 0
    else:
        print("⚠️  SOME TESTS FAILED")
        return 1

if __name__ == "__main__":
    sys.exit(main())