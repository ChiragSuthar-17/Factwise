from django.http import JsonResponse
from django.urls import include, path


def index(request):
    return JsonResponse({
        "app": "Team Project Planner",
        "usage": "POST /api/<service>/<action>/ with the JSON body",
        "services": ["users", "teams", "boards"],
        "try": "/api/users/list/",
    })


urlpatterns = [
    path("", index),
    path("api/", include("planner.urls")),
]