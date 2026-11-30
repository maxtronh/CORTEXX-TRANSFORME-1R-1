"""NEO Analytics CLI tool using Typer and Rich."""

import json
from typing import Optional
import typer
from pydantic import ValidationError
from rich.console import Console
from rich.table import Table

from ..client.cad_client import CADClient
from ..client.sbdb_client import SBDBClient
from ..models.cad import CADRequest, CADSort
from ..models.sbdb import SBDBRequest

app = typer.Typer(
    name="neo-api",
    help="NEO Analytics - JPL Small-Body Database (SBDB) and Close Approach Data (CAD) CLI",
    add_completion=False,
)
console = Console()


@app.command("sbdb")
def query_sbdb(
    des: Optional[str] = typer.Option(None, "--des", "-d", help="Object designation (e.g. '433', '2015 AB')"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Object name (e.g. 'Eros', 'Apophis')"),
    sstr: Optional[str] = typer.Option(None, "--sstr", "-s", help="Generic search string"),
    spk: Optional[int] = typer.Option(None, "--spk", help="Object SPK-ID"),
    phys: bool = typer.Option(False, "--phys/--no-phys", help="Include physical parameters"),
    ca: bool = typer.Option(False, "--ca/--no-ca", help="Include close approach data"),
    sentry: bool = typer.Option(False, "--sentry/--no-sentry", help="Include Sentry impact risk data"),
    json_output: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """Query JPL Small-Body Database for asteroid/comet details."""
    search_target = des or name or sstr
    if not search_target and spk is None:
        console.print("[bold red]Error:[/bold red] Please specify an object via --des, --name, --sstr, or --spk.")
        raise typer.Exit(code=1)

    req = SBDBRequest(
        sstr=search_target,
        des=des,
        spk=spk,
        phys_par=phys,
        ca=ca,
        sentry=sentry,
    )

    with SBDBClient() as client:
        try:
            res = client.query(req)
        except Exception as e:
            console.print(f"[bold red]API Error:[/bold red] {e}")
            raise typer.Exit(code=1)

    if json_output:
        console.print_json(res.model_dump_json(exclude_none=True))
        return

    obj = res.object
    if not obj:
        console.print(f"[yellow]No object data found in SBDB response.[/yellow]")
        return

    table = Table(title=f"SBDB Object: {obj.fullname or obj.name or search_target}", border_style="cyan")
    table.add_column("Property", style="bold green")
    table.add_column("Value", style="white")

    table.add_row("Designation", str(obj.pdes or "N/A"))
    table.add_row("Full Name", str(obj.fullname or "N/A"))
    table.add_row("SPK-ID", str(obj.spkid or "N/A"))
    table.add_row("NEO", "[green]Yes[/green]" if obj.neo else "[red]No[/red]")
    table.add_row("PHA", "[red]Yes (Potentially Hazardous)[/red]" if obj.pha else "[green]No[/green]")

    if obj.orbit:
        table.add_row("Orbit Class", str(obj.orbit.class_ or "N/A"))
        if obj.orbit.a is not None:
            table.add_row("Semi-Major Axis (a)", f"{obj.orbit.a:.4f} au")
        if obj.orbit.e is not None:
            table.add_row("Eccentricity (e)", f"{obj.orbit.e:.4f}")
        if obj.orbit.i is not None:
            table.add_row("Inclination (i)", f"{obj.orbit.i:.2f}°")
        if obj.orbit.per_y is not None:
            table.add_row("Orbital Period", f"{obj.orbit.per_y:.2f} years")
        if obj.orbit.moid is not None:
            table.add_row("Earth MOID", f"{obj.orbit.moid:.4f} au")

    if obj.phys_par:
        if obj.phys_par.diam is not None:
            table.add_row("Diameter", f"{obj.phys_par.diam} km")
        if obj.phys_par.albedo is not None:
            table.add_row("Albedo", f"{obj.phys_par.albedo}")
        if obj.phys_par.rot_per is not None:
            table.add_row("Rotation Period", f"{obj.phys_par.rot_per} hrs")
        if obj.phys_par.h is not None:
            table.add_row("Absolute Mag (H)", f"{obj.phys_par.h}")

    console.print(table)


@app.command("cad")
def query_cad(
    des: Optional[str] = typer.Option(None, "--des", "-d", help="Object designation"),
    date_min: Optional[str] = typer.Option(None, "--date-min", help="Earliest approach date (e.g. '2024-01-01', 'now')"),
    date_max: Optional[str] = typer.Option(None, "--date-max", help="Latest approach date (e.g. '2025-01-01', '+60')"),
    dist_min: Optional[str] = typer.Option(None, "--dist-min", help="Minimum distance (e.g. '0.01', '5LD')"),
    dist_max: Optional[str] = typer.Option(None, "--dist-max", help="Maximum distance (e.g. '0.05', '10LD')"),
    body: Optional[str] = typer.Option("Earth", "--body", "-b", help="Close approach body"),
    sort: Optional[CADSort] = typer.Option(
        None,
        "--sort",
        help="Sort key: date, dist, dist-min, v-inf, v-rel, h, object (prefix - for descending)",
    ),
    pha: bool = typer.Option(False, "--pha", help="Limit to PHAs"),
    nea: bool = typer.Option(False, "--nea", help="Limit to NEAs"),
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        "-l",
        min=1,
        help="Server-side cap on records returned (default: fetch all, display first 10)",
    ),
    limit_from: Optional[int] = typer.Option(
        None,
        "--limit-from",
        min=1,
        help="1-based record offset; requires --limit",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """Query JPL Close Approach Data (CAD) API with filters."""
    try:
        req = CADRequest(
            des=des,
            date_min=date_min,
            date_max=date_max,
            dist_min=dist_min,
            dist_max=dist_max,
            body=body,
            sort=sort,
            pha=pha,
            nea=nea,
            limit=limit,
            limit_from=limit_from,
        )
    except ValidationError as e:
        raise typer.BadParameter(str(e)) from e

    with CADClient() as client:
        try:
            res = client.query(req)
        except Exception as e:
            console.print(f"[bold red]API Error:[/bold red] {e}")
            raise typer.Exit(code=1)

    if json_output:
        console.print_json(res.model_dump_json(exclude_none=True))
        return

    display_limit = limit if limit is not None else 10
    table = Table(
        title=f"Close Approaches (Total matching: {res.total or res.count}, Showing: {min(len(res.close_approaches), display_limit)})",
        border_style="cyan",
    )
    table.add_column("Object", style="bold yellow")
    table.add_column("Date (UTC)", style="white")
    table.add_column("Distance (au)", style="cyan")
    table.add_column("Distance (LD)", style="magenta")
    table.add_column("V_rel (km/s)", style="green")
    table.add_column("Mag (H)", style="white")

    for ca in res.close_approaches[:display_limit]:
        dist_ld = f"{ca.distance_ld:.2f}" if ca.distance_ld is not None else "N/A"
        dist_au = f"{ca.dist:.6f}" if ca.dist is not None else "N/A"
        v_rel = f"{ca.v_rel:.2f}" if ca.v_rel is not None else "N/A"
        h = f"{ca.h:.1f}" if ca.h is not None else "N/A"
        table.add_row(ca.des or "N/A", ca.cd or "N/A", dist_au, dist_ld, v_rel, h)

    console.print(table)


@app.command("cad-earth")
def query_cad_earth(
    dist_max: str = typer.Option("10LD", "--dist-max", help="Maximum approach distance (e.g. '10LD', '0.05')"),
    date_min: str = typer.Option("now", "--date-min", help="Start date (default: 'now')"),
    date_max: str = typer.Option("+60", "--date-max", help="End date (default: '+60' days)"),
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        "-l",
        min=1,
        help="Server-side cap on records returned (default: fetch all, display first 10)",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """Get upcoming Earth close approaches."""
    with CADClient() as client:
        try:
            res = client.get_earth_approaches(
                date_min=date_min, date_max=date_max, dist_max=dist_max, limit=limit
            )
        except Exception as e:
            console.print(f"[bold red]API Error:[/bold red] {e}")
            raise typer.Exit(code=1)

    if json_output:
        console.print_json(res.model_dump_json(exclude_none=True))
        return

    display_limit = limit if limit is not None else 10
    table = Table(
        title=f"Earth Close Approaches within {dist_max} (Next {date_max})",
        border_style="magenta",
    )
    table.add_column("Designation", style="bold yellow")
    table.add_column("Date", style="white")
    table.add_column("Distance (LD)", style="magenta")
    table.add_column("Distance (au)", style="cyan")
    table.add_column("Rel Velocity (km/s)", style="green")

    for ca in res.close_approaches[:display_limit]:
        dist_ld = f"{ca.distance_ld:.2f}" if ca.distance_ld is not None else "N/A"
        dist_au = f"{ca.dist:.6f}" if ca.dist is not None else "N/A"
        v_rel = f"{ca.v_rel:.2f}" if ca.v_rel is not None else "N/A"
        table.add_row(ca.des or "N/A", ca.cd or "N/A", dist_ld, dist_au, v_rel)

    console.print(table)


@app.command("cad-object")
def query_cad_object(
    des: str = typer.Argument(..., help="Object designation (e.g. '433', '99942')"),
    date_min: Optional[str] = typer.Option(None, "--date-min", help="Start date (e.g. '2020-01-01')"),
    date_max: Optional[str] = typer.Option(None, "--date-max", help="End date (e.g. '2030-12-31')"),
    dist_max: Optional[str] = typer.Option(None, "--dist-max", help="Maximum distance"),
    body: Optional[str] = typer.Option(None, "--body", help="Close approach body (default: all)"),
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        "-l",
        min=1,
        help="Server-side cap on records returned (default: fetch all, display first 10)",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """Get close approaches for a specific asteroid or comet."""
    with CADClient() as client:
        try:
            res = client.get_object_approaches(
                des=des, date_min=date_min, date_max=date_max, dist_max=dist_max, body=body, limit=limit
            )
        except Exception as e:
            console.print(f"[bold red]API Error:[/bold red] {e}")
            raise typer.Exit(code=1)

    if json_output:
        console.print_json(res.model_dump_json(exclude_none=True))
        return

    display_limit = limit if limit is not None else 10
    table = Table(
        title=f"Close Approaches for {des}",
        border_style="yellow",
    )
    table.add_column("Date", style="white")
    table.add_column("Target Body", style="cyan")
    table.add_column("Distance (au)", style="yellow")
    table.add_column("Distance (LD)", style="magenta")
    table.add_column("Rel Velocity (km/s)", style="green")

    for ca in res.close_approaches[:display_limit]:
        dist_ld = f"{ca.distance_ld:.2f}" if ca.distance_ld is not None else "N/A"
        dist_au = f"{ca.dist:.6f}" if ca.dist is not None else "N/A"
        v_rel = f"{ca.v_rel:.2f}" if ca.v_rel is not None else "N/A"
        table.add_row(ca.cd or "N/A", ca.body or "Earth", dist_au, dist_ld, v_rel)

    console.print(table)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
