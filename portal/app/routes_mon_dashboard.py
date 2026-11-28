"""Monitoring dashboard: one read-only call with every category's KPIs. Needs the monitoring `view` grant."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import mon, mon_dashboard
from .routes_mon import _need
from .web import json_response, read


@_need("view")
async def dashboard(request):
    demo = await run_in_threadpool(mon.mode) == "demo"
    return json_response(await run_in_threadpool(mon_dashboard.build, demo))


routes = [Route("/api/mon/dashboard", read(dashboard))]
