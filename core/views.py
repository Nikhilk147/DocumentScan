from django.shortcuts import render

def healthz(request):
    """Liveness + DB check. Used by Docker / hosting platforms."""
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        return JsonResponse({"status": "ok"})
    except Exception as exc:  # noqa: BLE001
        return JsonResponse({"status": "error", "detail": str(exc)}, status=503)
