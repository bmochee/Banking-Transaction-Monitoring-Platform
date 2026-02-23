#!/usr/bin/env python3
"""
Quick Orchestration Readiness Check

This script performs a quick check to verify that the orchestration setup
is ready for testing.

Usage:
    python scripts/verify_orchestration_ready.py
"""

import os
import subprocess
import sys
from typing import List, Tuple


def check_docker_running() -> bool:
    """Check if Docker is running"""
    try:
        subprocess.run(['docker', 'ps'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def check_container_running(container_name: str) -> bool:
    """Check if a specific container is running"""
    try:
        result = subprocess.run(
            ['docker', 'ps', '--filter', f'name={container_name}', '--format', '{{.Names}}'],
            capture_output=True,
            text=True,
            check=True
        )
        return container_name in result.stdout
    except subprocess.CalledProcessError:
        return False


def check_file_exists(file_path: str) -> bool:
    """Check if a file exists"""
    return os.path.exists(file_path)


def main():
    """Main verification function"""
    print("=" * 80)
    print("ORCHESTRATION READINESS CHECK")
    print("=" * 80)
    
    checks = []
    all_passed = True
    
    # Check Docker
    print("\n1. Checking Docker...")
    if check_docker_running():
        print("   ✓ Docker is running")
        checks.append(("Docker", True))
    else:
        print("   ✗ Docker is not running or not installed")
        checks.append(("Docker", False))
        all_passed = False
    
    # Check containers
    print("\n2. Checking Docker containers...")
    containers = [
        'banking-postgres',
        'airflow-postgres',
        'airflow-webserver',
        'airflow-scheduler'
    ]
    
    for container in containers:
        if check_container_running(container):
            print(f"   ✓ {container} is running")
            checks.append((container, True))
        else:
            print(f"   ✗ {container} is not running")
            checks.append((container, False))
            all_passed = False
    
    # Check DAG files
    print("\n3. Checking DAG files...")
    dag_files = [
        'dags/etl_pipeline_dag.py',
        'dags/feature_engineering_dag.py',
        'dags/ml_pipeline_dag.py'
    ]
    
    for dag_file in dag_files:
        if check_file_exists(dag_file):
            print(f"   ✓ {dag_file} exists")
            checks.append((dag_file, True))
        else:
            print(f"   ✗ {dag_file} not found")
            checks.append((dag_file, False))
            all_passed = False
    
    # Check configuration files
    print("\n4. Checking configuration files...")
    config_files = [
        'docker-compose.yml',
        '.env.example'
    ]
    
    for config_file in config_files:
        if check_file_exists(config_file):
            print(f"   ✓ {config_file} exists")
            checks.append((config_file, True))
        else:
            print(f"   ✗ {config_file} not found")
            checks.append((config_file, False))
            all_passed = False
    
    # Check test scripts
    print("\n5. Checking test scripts...")
    test_scripts = [
        'scripts/trigger_dag.py',
        'scripts/monitor_airflow_pipelines.py',
        'scripts/test_orchestration.py'
    ]
    
    for script in test_scripts:
        if check_file_exists(script):
            print(f"   ✓ {script} exists")
            checks.append((script, True))
        else:
            print(f"   ✗ {script} not found")
            checks.append((script, False))
            all_passed = False
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    passed = sum(1 for _, status in checks if status)
    total = len(checks)
    
    print(f"\nChecks passed: {passed}/{total}")
    
    if all_passed:
        print("\n✓ ALL CHECKS PASSED - Orchestration is ready for testing!")
        print("\nNext steps:")
        print("  1. Run: python scripts/test_orchestration.py")
        print("  2. Or access Airflow UI: http://localhost:8080")
        print("  3. Or follow manual testing guide: docs/orchestration_testing_guide.md")
        return 0
    else:
        print("\n✗ SOME CHECKS FAILED - Please fix the issues above")
        print("\nCommon fixes:")
        print("  • Start Docker: docker-compose up -d")
        print("  • Check logs: docker-compose logs")
        print("  • Verify file paths and permissions")
        return 1


if __name__ == '__main__':
    sys.exit(main())
