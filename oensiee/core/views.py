from django.shortcuts import render


def index(request):
    """Render a simple index page using the global templates folder."""
    return render(request, "core/index.html")
