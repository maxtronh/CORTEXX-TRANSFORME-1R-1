"""Example queries for NEO Analytics API."""

import sys
from pathlib import Path

# Ensure src is on sys.path for direct script execution
_SRC_PATH = Path(__file__).resolve().parent.parent / "src"
if str(_SRC_PATH) not in sys.path:
    sys.path.insert(0, str(_SRC_PATH))

from neo_api.client.sbdb_client import SBDBClient
from neo_api.client.cad_client import CADClient


def example_sbdb_basic():
    """Basic SBDB query for a known asteroid."""
    print("=== SBDB: Query 433 Eros ===")
    with SBDBClient() as client:
        response = client.get_with_physical("433")
        obj = response.object
        print(f"Name: {obj.fullname}")
        print(f"SPK-ID: {obj.spkid}")
        print(f"NEO: {obj.neo}, PHA: {obj.pha}")
        if obj.phys_par:
            if obj.phys_par.diam is not None:
                print(f"Diameter: {obj.phys_par.diam} km")
            if obj.phys_par.albedo is not None:
                print(f"Albedo: {obj.phys_par.albedo}")
            if obj.phys_par.rot_per is not None:
                print(f"Rotation period: {obj.phys_par.rot_per} hours")
        if obj.orbit:
            print(f"Orbit class: {obj.orbit.class_}")
            if obj.orbit.a is not None:
                print(f"Semi-major axis: {obj.orbit.a} au")
            if obj.orbit.e is not None:
                print(f"Eccentricity: {obj.orbit.e}")
            if obj.orbit.i is not None:
                print(f"Inclination: {obj.orbit.i} deg")
            if obj.orbit.per_y is not None:
                print(f"Period: {obj.orbit.per_y:.2f} years")
            if obj.orbit.moid is not None:
                print(f"MOID: {obj.orbit.moid} au")
        print(f"API version: {response.api_version}")
        print()


def example_sbdb_by_name():
    """SBDB query by name."""
    print("=== SBDB: Query by name 'Apophis' ===")
    with SBDBClient() as client:
        response = client.query_by_name("Apophis")
        if response.object:
            obj = response.object
            print(f"Name: {obj.fullname}")
            print(f"Designation: {obj.pdes}")
            print(f"NEO: {obj.neo}, PHA: {obj.pha}")
            if obj.phys_par:
                print(f"Diameter: {obj.phys_par.diam} km")
            if obj.orbit:
                print(f"Orbit class: {obj.orbit.class_}")
        print()


def example_sbdb_with_sentry():
    """SBDB query with Sentry risk data."""
    print("=== SBDB: Query with Sentry data ===")
    with SBDBClient() as client:
        response = client.get_with_sentry("99942")  # Apophis
        obj = response.object
        if obj.sentry:
            print(f"Sentry entries: {len(obj.sentry)}")
            for s in obj.sentry[:3]:
                print(f"  Date: {s.date}, IP: {s.ip:.2e}, TS: {s.ts}, PS: {s.ps:.2f}")
        else:
            print("No Sentry risk data")
        print()


def example_cad_earth_approaches():
    """CAD query for Earth close approaches."""
    print("=== CAD: Earth close approaches (next 30 days) ===")
    with CADClient() as client:
        response = client.get_earth_approaches(date_min="now", date_max="+30", dist_max="5LD")
        print(f"Total: {response.total}, Returned: {response.count}")
        for ca in response.close_approaches[:5]:
            dist_ld = ca.distance_ld if ca.distance_ld is not None else 0
            print(f"  {ca.cd}: {ca.des} at {ca.dist:.6f} au ({dist_ld:.2f} LD), "
                  f"v_rel={ca.v_rel:.2f} km/s, H={ca.h:.1f}, class={ca.class_}")
        print()


def example_cad_object_approaches():
    """CAD query for specific object approaches."""
    print("=== CAD: 433 Eros close approaches (2020-2030) ===")
    with CADClient() as client:
        response = client.get_object_approaches(
            "433",
            date_min="2020-01-01",
            date_max="2030-12-31",
            dist_max="0.3",
        )
        print(f"Total: {response.total}, Returned: {len(response.close_approaches)}")
        for ca in response.close_approaches:
            dist_ld = ca.distance_ld if ca.distance_ld is not None else 0
            print(f"  {ca.cd}: {ca.dist:.6f} au ({dist_ld:.2f} LD), "
                  f"v_rel={ca.v_rel:.2f} km/s, body={ca.body}")
        print()


def example_cad_neo_approaches():
    """CAD query for NEO approaches."""
    print("=== CAD: NEO approaches within 10 LD (next 60 days) ===")
    with CADClient() as client:
        response = client.get_neo_approaches(date_min="now", date_max="+60", dist_max="10LD")
        print(f"Total: {response.total}, Returned: {response.count}")
        by_object = {}
        for ca in response.close_approaches:
            if ca.des not in by_object:
                by_object[ca.des] = []
            by_object[ca.des].append(ca)

        for des, approaches in list(by_object.items())[:5]:
            print(f"  {des}: {len(approaches)} approaches")
            for ca in approaches[:2]:
                dist_ld = ca.distance_ld if ca.distance_ld is not None else 0
                print(f"    {ca.cd}: {dist_ld:.2f} LD, v_rel={ca.v_rel:.2f} km/s")
        print()


def example_cad_pha_approaches():
    """CAD query for PHA approaches."""
    print("=== CAD: PHA approaches within 0.05 au (next year) ===")
    with CADClient() as client:
        response = client.get_pha_approaches(date_min="now", date_max="+365", dist_max="0.05")
        print(f"Total: {response.total}, Returned: {response.count}")
        for ca in response.close_approaches[:5]:
            dist_ld = ca.distance_ld if ca.distance_ld is not None else 0
            print(f"  {ca.cd}: {ca.des} at {dist_ld:.2f} LD, "
                  f"v_rel={ca.v_rel:.2f} km/s, H={ca.h:.1f}")
        print()


def example_provenance():
    """Demonstrate provenance tracking."""
    print("=== Provenance Tracking ===")
    with SBDBClient() as client:
        response = client.get_with_physical("433")
        print(f"API Version: {response.api_version}")
        print(f"Request Time: {response.request_timestamp.isoformat()}")
        print(f"Request Params: {response.request_params}")
        print()


if __name__ == "__main__":
    print("NEO Analytics API Examples")
    print("=" * 50)
    print()

    try:
        example_sbdb_basic()
        example_sbdb_by_name()
        example_sbdb_with_sentry()
        example_cad_earth_approaches()
        example_cad_object_approaches()
        example_cad_neo_approaches()
        example_cad_pha_approaches()
        example_provenance()
    except Exception as e:
        print(f"Error (network may be unavailable): {e}")
        print("Run tests with: pytest tests/ -v -m offline")