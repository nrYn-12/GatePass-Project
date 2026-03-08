from django.contrib import admin
from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'hostel_name', 'room_number')
    list_filter = ('role', 'hostel_name')
    search_fields = ('username', 'email', 'roll_number')

# Register your models here.
