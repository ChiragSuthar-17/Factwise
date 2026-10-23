"""Thin HTTP layer: POST /api/<service>/<action>/ with the JSON string as body."""
import inspect
import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from . import container
from .errors import ApiError

# public URL action -> (service attribute, method name)
ROUTES = {
    "users": {
        "create": "create_user", "list": "list_users", "describe": "describe_user",
        "update": "update_user", "teams": "get_user_teams",
    },
    "teams": {
        "create": "create_team", "list": "list_teams", "describe": "describe_team",
        "update": "update_team", "add_users": "add_users_to_team",
        "remove_users": "remove_users_from_team", "users": "list_team_users",
    },
    "boards": {
        "create": "create_board", "close": "close_board", "add_task": "add_task",
        "update_task_status": "update_task_status", "list": "list_boards",
        "export": "export_board",
    },
}


@csrf_exempt
def dispatch(request, service, action):
    method_name = ROUTES.get(service, {}).get(action)
    if method_name is None:
        return JsonResponse({"error": "not_found", "message": "unknown endpoint"}, status=404)
    method = getattr(getattr(container.get_services(), service), method_name)
    takes_body = len(inspect.signature(method).parameters) > 0
    if request.method != ("POST" if takes_body else "GET"):
        return JsonResponse({"error": "method_not_allowed",
                             "message": "use POST" if takes_body else "use GET"}, status=405)
    try:
        result = method(request.body.decode("utf-8")) if takes_body else method()
    except ApiError as exc:
        return JsonResponse({"error": exc.code, "message": str(exc)}, status=exc.status)
    except UnicodeDecodeError:
        return JsonResponse({"error": "validation_error", "message": "body must be UTF-8"},
                            status=400)
    return HttpResponse(result or json.dumps({}), content_type="application/json")
