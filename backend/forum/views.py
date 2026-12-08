from django.shortcuts import render

# Create your views here.


def main(request):
    return render(request, "index.html")


def fil(request):
    return render(request, "fil.html")


def sujet(request):
    return render(request, "sujet.html")
