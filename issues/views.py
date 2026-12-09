from django.http import HttpResponse
from django.shortcuts import render
from django.views.generic import TemplateView


def home(request):
    """Render a brief, accurate introduction to the planned product."""
    highlights = [
        'Route organizational issues to the right department',
        'Let community impact inform issue priority',
        'Coordinate work across departments',
        'Make stalled work visible for human follow-up',
    ]
    return render(request, 'issues/home.html', {'highlights': highlights})


class AboutView(TemplateView):
    template_name = 'issues/about.html'


def health(request):
    return HttpResponse('OK')
