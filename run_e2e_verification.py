import os
import sys
import time
import subprocess
import requests

def main():
    print("=" * 70)
    print("STARTING END-TO-END INTEGRATION TEST")
    print("=" * 70)

    # 1. Start Python FastAPI ML Service
    print("\n[1/5] Launching Python FastAPI ML Service on port 8000...")
    python_exe = sys.executable
    ml_env = os.environ.copy()
    ml_env["PYTHONPATH"] = "ml-service"

    ml_proc = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd="ml-service",
        env=ml_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Wait for ML service to come online
    ml_online = False
    for attempt in range(25):
        time.sleep(1)
        try:
            r = requests.get("http://127.0.0.1:8000/health", timeout=2)
            if r.status_code == 200:
                print(f"  -> Python ML Service is ONLINE (status: {r.json().get('status')})")
                ml_online = True
                break
        except Exception:
            pass

    if not ml_online:
        print("  -> ERROR: Python ML Service failed to start!")
        ml_proc.kill()
        sys.exit(1)

    # 2. Start Node.js Express Backend
    print("\n[2/5] Launching Node.js Express Backend on port 5000...")
    node_proc = subprocess.Popen(
        ["node", "server.js"],
        cwd="backend",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    node_online = False
    for attempt in range(15):
        time.sleep(1)
        try:
            r = requests.get("http://127.0.0.1:5000/api/health", timeout=2)
            if r.status_code == 200:
                print(f"  -> Node.js Express Backend is ONLINE: {r.json()}")
                node_online = True
                break
        except Exception:
            pass

    if not node_online:
        print("  -> ERROR: Node.js Express Backend failed to start!")
        ml_proc.kill()
        node_proc.kill()
        sys.exit(1)

    # 3. Test Full Integration API Suite
    print("\n[3/5] Executing API verification suite through Node.js (port 5000)...")
    results = []

    try:
        # A. Auth Login
        print("  Testing POST /api/auth/login...")
        login_res = requests.post("http://127.0.0.1:5000/api/auth/login", json={
            "emailOrUsername": "admin",
            "password": "Admin@123"
        }, timeout=5)
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        login_data = login_res.json()
        token = login_data["token"]
        print(f"    ✓ Auth Success: Logged in as {login_data['user']['full_name']} ({login_data['user']['role']})")
        results.append(("POST /api/auth/login", "PASS"))

        headers = {"Authorization": f"Bearer {token}"}

        # B. Auth Me
        print("  Testing GET /api/auth/me (Protected Route)...")
        me_res = requests.get("http://127.0.0.1:5000/api/auth/me", headers=headers, timeout=5)
        assert me_res.status_code == 200
        print(f"    ✓ Auth Me Success: Verified user ID {me_res.json()['user']['id']}")
        results.append(("GET /api/auth/me", "PASS"))

        # C. Dashboard Overview
        print("  Testing GET /api/dashboard/overview...")
        dash_res = requests.get("http://127.0.0.1:5000/api/dashboard/overview", timeout=10)
        assert dash_res.status_code == 200
        dash_data = dash_res.json()
        assert "metrics" in dash_data
        print(f"    ✓ Dashboard Success: Total Obs: {dash_data['metrics']['total_observations']:,}, Mean LST: {dash_data['metrics']['average_predicted_lst']}°C")
        results.append(("GET /api/dashboard/overview", "PASS"))

        # D. Dataset Metadata & Years
        print("  Testing GET /api/dataset/metadata & /api/dataset/years...")
        meta_res = requests.get("http://127.0.0.1:5000/api/dataset/metadata", timeout=10)
        assert meta_res.status_code == 200
        years_res = requests.get("http://127.0.0.1:5000/api/dataset/years", timeout=10)
        assert years_res.status_code == 200
        print(f"    ✓ Dataset Success: {meta_res.json()['metadata']['total_columns']} columns, Years: {years_res.json()['historical_years']}")
        results.append(("GET /api/dataset/metadata & years", "PASS"))

        # E. Map Data for Pune Heat Map
        print("  Testing GET /api/predictions/run_pune_2025_baseline/map-data...")
        map_res = requests.get("http://127.0.0.1:5000/api/predictions/run_pune_2025_baseline/map-data?max_points=100", timeout=30)
        print(f"    map-data response status: {map_res.status_code}, text: {map_res.text[:200]}")
        assert map_res.status_code == 200, f"Map-data failed with {map_res.status_code}: {map_res.text}"
        map_data = map_res.json()
        assert len(map_data["points"]) > 0
        sample_pt = map_data["points"][0]
        print(f"    ✓ Map Data Success: Returned {len(map_data['points'])} points. Sample point: LST {sample_pt['lst']}°C at [{sample_pt['lat']}, {sample_pt['lon']}] ({sample_pt['ward']})")
        results.append(("GET /api/predictions/:id/map-data", "PASS"))

        # F. Global SHAP Explainability
        print("  Testing GET /api/shap/global...")
        shap_res = requests.get("http://127.0.0.1:5000/api/shap/global", timeout=15)
        assert shap_res.status_code == 200
        shap_data = shap_res.json()
        assert len(shap_data["feature_importance"]) > 0
        top_driver = shap_data["feature_importance"][0]
        print(f"    ✓ SHAP Success: Top driver is {top_driver['feature']} with mean |SHAP| {top_driver['mean_abs_shap']}°C")
        results.append(("GET /api/shap/global", "PASS"))

        # G. Environmental Analysis
        print("  Testing GET /api/environment/overview...")
        env_res = requests.get("http://127.0.0.1:5000/api/environment/overview", timeout=15)
        assert env_res.status_code == 200
        env_data = env_res.json()
        assert len(env_data["correlations"]) > 0
        print(f"    ✓ Environment Success: {len(env_data['correlations'])} feature correlations calculated.")
        results.append(("GET /api/environment/overview", "PASS"))

        # H. Recommendations
        print("  Testing GET /api/recommendations/run_pune_2025_baseline...")
        rec_res = requests.get("http://127.0.0.1:5000/api/recommendations/run_pune_2025_baseline", timeout=15)
        assert rec_res.status_code == 200
        rec_data = rec_res.json()
        assert len(rec_data["recommendation_list"]) > 0
        print(f"    ✓ Recommendations Success: Generated strategies for {len(rec_data['recommendation_list'])} regions.")
        results.append(("GET /api/recommendations/:id", "PASS"))

        # I. Reports
        print("  Testing GET /api/reports/run_pune_2025_baseline...")
        rep_res = requests.get("http://127.0.0.1:5000/api/reports/run_pune_2025_baseline", timeout=10)
        assert rep_res.status_code == 200
        print(f"    ✓ Report Success: Markdown report retrieved ({len(rep_res.json()['markdown'])} bytes).")
        results.append(("GET /api/reports/:id", "PASS"))

    except Exception as e:
        print(f"  -> ERROR during API test: {e}")
        results.append(("Integration Suite", f"FAIL: {e}"))
    finally:
        # 4. Graceful Shutdown
        print("\n[4/5] Terminating test background services...")
        ml_proc.terminate()
        node_proc.terminate()
        time.sleep(1)
        ml_proc.kill()
        node_proc.kill()
        print("  -> Subprocesses terminated.")

    # 5. Summary
    print("\n[5/5] END-TO-END TEST RESULTS SUMMARY:")
    all_passed = True
    for name, status in results:
        print(f"  {name.ljust(40)}: {status}")
        if status != "PASS":
            all_passed = False

    print("=" * 70)
    if all_passed:
        print("ALL END-TO-END INTEGRATION TESTS PASSED SUCCESSFULLY!")
    else:
        print("SOME TESTS FAILED.")
    print("=" * 70)

if __name__ == "__main__":
    main()
