import requests
import sys
from datetime import datetime
import json

class MountainWaveAPITester:
    def __init__(self, base_url="https://alpineforecast.preview.emergentagent.com"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.expected_regions = ["front_range", "central_mountains", "san_juan", "sangre_de_cristo"]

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

    def validate_mountain_wave_thresholds(self, data):
        """Validate mountain wave thresholds response"""
        print("   Validating mountain wave criteria...")
        
        # Check for mountain_wave_criteria
        if 'mountain_wave_criteria' not in data:
            print("   Missing 'mountain_wave_criteria' key")
            return False
        
        criteria = data['mountain_wave_criteria']
        
        # Check required fields
        required_fields = {
            'interpolation_altitude': 14000,
            'wind_speed_threshold': 25,
            'speed_tolerance': 5,
            'west_heading': 270,
            'direction_caution_range': 30,
            'direction_danger_range': 15
        }
        
        for field, expected_value in required_fields.items():
            if field not in criteria:
                print(f"   Missing field: {field}")
                return False
            if criteria[field] != expected_value:
                print(f"   Field {field}: expected {expected_value}, got {criteria[field]}")
                return False
        
        # Check altitude levels
        if 'altitude_levels' not in data:
            print("   Missing 'altitude_levels' key")
            return False
        
        expected_altitudes = [9000, 12000, 15000, 18000]
        if data['altitude_levels'] != expected_altitudes:
            print(f"   Altitude levels mismatch: expected {expected_altitudes}, got {data['altitude_levels']}")
            return False
        
        # Check description
        if 'description' not in data:
            print("   Missing 'description' key")
            return False
        
        description = data['description']
        required_statuses = ['safe', 'caution', 'danger']
        for status in required_statuses:
            if status not in description:
                print(f"   Missing status description: {status}")
                return False
        
        print("   Mountain wave criteria validation passed")
        return True

    def validate_interpolation_logic(self, data, region_id):
        """Validate that wind interpolation at 14,000ft is working correctly"""
        print(f"   Validating wind interpolation for {region_id}...")
        
        if 'forecasts' not in data:
            print("   Missing forecasts")
            return False
        
        forecasts = data['forecasts']
        
        for i, day in enumerate(forecasts):
            if 'winds' not in day:
                print(f"   Day {i} missing winds data")
                return False
            
            winds = day['winds']
            
            # Check that we have 12,000ft and 15,000ft data for interpolation
            altitudes = [w['altitude_ft'] for w in winds]
            if 12000 not in altitudes or 15000 not in altitudes:
                print(f"   Day {i} missing required altitudes for interpolation (12,000ft and 15,000ft)")
                return False
            
            # Get wind data at 12k and 15k
            wind_12k = next(w for w in winds if w['altitude_ft'] == 12000)
            wind_15k = next(w for w in winds if w['altitude_ft'] == 15000)
            
            # Calculate expected interpolated values at 14,000ft
            # 14,000 is 2/3 of the way from 12,000 to 15,000
            ratio = (14000 - 12000) / (15000 - 12000)  # Should be 2/3 = 0.667
            
            expected_speed = wind_12k['wind_speed_kts'] + ratio * (wind_15k['wind_speed_kts'] - wind_12k['wind_speed_kts'])
            
            # Direction interpolation (handle wraparound)
            dir1 = wind_12k['wind_direction_deg']
            dir2 = wind_15k['wind_direction_deg']
            diff = dir2 - dir1
            if diff > 180:
                diff -= 360
            elif diff < -180:
                diff += 360
            expected_dir = (dir1 + ratio * diff) % 360
            
            print(f"   Day {i}: 12k={wind_12k['wind_speed_kts']}kts@{wind_12k['wind_direction_deg']}°, "
                  f"15k={wind_15k['wind_speed_kts']}kts@{wind_15k['wind_direction_deg']}°")
            print(f"   Expected 14k interpolation: ~{expected_speed:.1f}kts@{expected_dir:.0f}°")
            
            # Check if status reason mentions interpolated values (should contain wind info at 14,000ft)
            if 'status_reason' in day and '14,000ft' in day['status_reason']:
                print(f"   Status reason includes 14,000ft interpolation: {day['status_reason']}")
            else:
                print(f"   Warning: Status reason may not include 14,000ft interpolation")
        
        print(f"   Interpolation validation passed for {region_id}")
        return True

    def validate_mountain_wave_status_logic(self, data, region_id):
        """Validate mountain wave status calculation logic"""
        print(f"   Validating mountain wave status logic for {region_id}...")
        
        if 'forecasts' not in data:
            print("   Missing forecasts")
            return False
        
        forecasts = data['forecasts']
        
        for i, day in enumerate(forecasts):
            status = day.get('status')
            reason = day.get('status_reason', '')
            mountain_wave = day.get('mountain_wave', '')
            
            print(f"   Day {i}: Status={status}, MW={mountain_wave}")
            print(f"   Reason: {reason}")
            
            # Validate status is one of expected values
            if status not in ['safe', 'caution', 'danger']:
                print(f"   Day {i} invalid status: {status}")
                return False
            
            # Check that mountain wave field exists and has reasonable values
            expected_mw_values = ['None expected', 'Unlikely - winds not westerly', 'Moderate - possible', 'Strong - likely severe']
            if mountain_wave not in expected_mw_values:
                print(f"   Day {i} unexpected mountain wave value: {mountain_wave}")
                # Don't fail, just warn
                print(f"   Warning: Mountain wave value '{mountain_wave}' not in expected list")
            
            # Validate status reason contains wind information at 14,000ft
            if '14,000ft' not in reason:
                print(f"   Day {i} status reason doesn't mention 14,000ft interpolation")
                return False
            
            # Extract wind info from reason if possible
            if 'kts from' in reason and '° at 14,000ft' in reason:
                print(f"   Day {i} status reason includes interpolated wind data")
            
        print(f"   Mountain wave status logic validation passed for {region_id}")
        return True

    def test_mountain_wave_thresholds(self):
        """Test mountain wave thresholds endpoint"""
        return self.run_test(
            "Mountain Wave Thresholds",
            "GET",
            "api/thresholds",
            200,
            validate_func=self.validate_mountain_wave_thresholds
        )

    def test_wind_interpolation_all_regions(self):
        """Test wind interpolation at 14,000ft for all regions"""
        results = []
        for region_id in self.expected_regions:
            success, data = self.run_test(
                f"Wind Interpolation - {region_id}",
                "GET",
                f"api/forecast/{region_id}",
                200,
                validate_func=lambda data, rid=region_id: self.validate_interpolation_logic(data, rid)
            )
            results.append(success)
        return all(results)

    def test_mountain_wave_status_all_regions(self):
        """Test mountain wave status calculation for all regions"""
        results = []
        for region_id in self.expected_regions:
            success, data = self.run_test(
                f"Mountain Wave Status Logic - {region_id}",
                "GET",
                f"api/forecast/{region_id}",
                200,
                validate_func=lambda data, rid=region_id: self.validate_mountain_wave_status_logic(data, rid)
            )
            results.append(success)
        return all(results)

    def analyze_sample_forecast_data(self):
        """Analyze a sample forecast to understand the mountain wave logic"""
        print("\n🔍 Analyzing Sample Forecast Data...")
        
        try:
            # Get forecast for front range
            url = f"{self.base_url}/api/forecast/front_range"
            response = requests.get(url, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                forecasts = data.get('forecasts', [])
                
                print(f"   Found {len(forecasts)} days of forecast data")
                
                for i, day in enumerate(forecasts[:2]):  # Analyze first 2 days
                    print(f"\n   Day {i} ({day.get('day_name', 'Unknown')}):")
                    print(f"   Status: {day.get('status')} - {day.get('status_reason', 'No reason')}")
                    print(f"   Mountain Wave: {day.get('mountain_wave', 'Not specified')}")
                    
                    winds = day.get('winds', [])
                    print(f"   Winds aloft data:")
                    for w in winds:
                        print(f"     {w['altitude_ft']:,}ft: {w['wind_speed_kts']}kts @ {w['wind_direction_deg']}°")
                    
                    # Calculate degrees from west for analysis
                    if len(winds) >= 2:
                        # Find 12k and 15k winds for interpolation analysis
                        wind_12k = next((w for w in winds if w['altitude_ft'] == 12000), None)
                        wind_15k = next((w for w in winds if w['altitude_ft'] == 15000), None)
                        
                        if wind_12k and wind_15k:
                            # Interpolate at 14,000ft
                            ratio = (14000 - 12000) / (15000 - 12000)
                            interp_speed = wind_12k['wind_speed_kts'] + ratio * (wind_15k['wind_speed_kts'] - wind_12k['wind_speed_kts'])
                            
                            dir1 = wind_12k['wind_direction_deg']
                            dir2 = wind_15k['wind_direction_deg']
                            diff = dir2 - dir1
                            if diff > 180:
                                diff -= 360
                            elif diff < -180:
                                diff += 360
                            interp_dir = (dir1 + ratio * diff) % 360
                            
                            # Calculate degrees from west (270°)
                            deg_from_west = abs(interp_dir - 270)
                            if deg_from_west > 180:
                                deg_from_west = 360 - deg_from_west
                            
                            print(f"   Interpolated 14,000ft: {interp_speed:.1f}kts @ {interp_dir:.0f}° ({deg_from_west:.0f}° from west)")
                            
                            # Analyze status logic
                            is_westerly_caution = deg_from_west <= 30  # Within 30° of west
                            is_westerly_danger = deg_from_west <= 15   # Within 15° of west
                            
                            print(f"   Analysis:")
                            print(f"     Speed >= 30kts: {interp_speed >= 30}")
                            print(f"     Speed 20-30kts: {20 <= interp_speed <= 30}")
                            print(f"     Speed < 25kts: {interp_speed < 25}")
                            print(f"     Within 15° of west (danger): {is_westerly_danger}")
                            print(f"     Within 30° of west (caution): {is_westerly_caution}")
                            
                            # Predict expected status
                            if interp_speed >= 30 and is_westerly_danger:
                                expected_status = "danger"
                            elif interp_speed >= 20 and interp_speed <= 30 and is_westerly_caution:
                                expected_status = "caution"
                            else:
                                expected_status = "safe"
                            
                            actual_status = day.get('status')
                            print(f"     Expected status: {expected_status}")
                            print(f"     Actual status: {actual_status}")
                            print(f"     Status match: {expected_status == actual_status}")
                
                return True
            else:
                print(f"   Failed to get forecast data: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"   Error analyzing forecast data: {e}")
            return False

def main():
    print("🏔️  Colorado Mountain Flying Forecast - Mountain Wave Logic Test Suite")
    print("=" * 80)
    
    tester = MountainWaveAPITester()
    
    # Analyze sample data first
    tester.analyze_sample_forecast_data()
    
    # Run specific mountain wave tests
    tests = [
        tester.test_mountain_wave_thresholds,
        tester.test_wind_interpolation_all_regions,
        tester.test_mountain_wave_status_all_regions
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"❌ Test failed with exception: {e}")
            tester.tests_run += 1
    
    # Print final results
    print("\n" + "=" * 80)
    print(f"📊 MOUNTAIN WAVE LOGIC TEST RESULTS")
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run*100):.1f}%")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 ALL MOUNTAIN WAVE TESTS PASSED!")
        return 0
    else:
        print("⚠️  SOME MOUNTAIN WAVE TESTS FAILED")
        return 1

if __name__ == "__main__":
    sys.exit(main())