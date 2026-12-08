from django.shortcuts import render

# Create your views here.


def main(request):
    return render(request, "index.html")


def fil(request):
    return render(request, "fil.html")


def sujet(request):
    return render(request, "sujet.html")


def err404(request, exception):
    return render(request, "404.html", status=404)


def err500(request):
    return render(request, "500.html", status=500)
