from django.contrib import admin

from .models import Alert, Event

admin.site.register(Event)
admin.site.register(Alert)
