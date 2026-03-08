from django.contrib import admin
from .models import GatePassRequest, LeaveRequest


@admin.register(GatePassRequest)
class GatePassAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'from_time', 'to_time', 'status')
    list_filter = ('status',)
    search_fields = ('student__username', 'reason')


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'start_date', 'end_date', 'advisor_status', 'hod_status', 'warden_status')
    list_filter = ('advisor_status', 'hod_status', 'warden_status')
    search_fields = ('student__username', 'reason')

# Register your models here.
