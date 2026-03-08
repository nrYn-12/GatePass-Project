#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hms.settings')
django.setup()

from requests_app.models import LeaveRequest, RequestStatus
from accounts.models import User

# Get student1
student = User.objects.get(username='student1')
print(f'Student: {student.get_full_name()}')
print(f'Advisor: {student.advisor.get_full_name() if student.advisor else "None"}')
print(f'HOD: {student.hod.get_full_name() if student.hod else "None"}')
print(f'Warden: {student.warden.get_full_name() if student.warden else "None"}')
print()

# Check all leave requests for student1
leaves = LeaveRequest.objects.filter(student=student)
print(f'Leave requests for {student.get_full_name()}: {leaves.count()}')
for leave in leaves:
    print(f'  LV-{leave.id:04d}: Advisor={leave.advisor_status}, HOD={leave.hod_status}, Warden={leave.warden_status}')

# Also check what the HOD can see
print()
print('DEBUGGING HOD VIEW:')
hod = User.objects.get(username='hod1')
pending_for_hod = LeaveRequest.objects.filter(
    advisor_status=RequestStatus.APPROVED,
    hod_status=RequestStatus.PENDING,
    student__hod=hod,
)
print(f'HOD can see {pending_for_hod.count()} pending requests')
for leave in pending_for_hod:
    print(f'  LV-{leave.id:04d}: {leave.student.get_full_name()}')

# Check what the Warden can see
print()
print('DEBUGGING WARDEN VIEW:')
warden = User.objects.get(username='warden1')
pending_for_warden = LeaveRequest.objects.filter(
    hod_status=RequestStatus.APPROVED,
    warden_status=RequestStatus.PENDING,
    student__warden=warden,
)
print(f'Warden can see {pending_for_warden.count()} pending requests')
for leave in pending_for_warden:
    print(f'  LV-{leave.id:04d}: {leave.student.get_full_name()}')
