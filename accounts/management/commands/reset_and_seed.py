from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import datetime, timedelta
from accounts.models import User
from requests_app.models import GatePassRequest, LeaveRequest, RequestStatus


class Command(BaseCommand):
    help = 'Reset all data and seed with fresh sample data for testing'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('\n=== Starting Fresh Data Seed ===\n'))
        
        User = get_user_model()
        
        # Delete old data
        self.stdout.write(self.style.WARNING('Deleting old data...'))
        GatePassRequest.objects.all().delete()
        LeaveRequest.objects.all().delete()
        User.objects.all().delete()
        self.stdout.write(self.style.SUCCESS('✓ Old data deleted\n'))

        # ==================== ADMIN ====================
        self.stdout.write(self.style.WARNING('Creating Admin...'))
        admin = User.objects.create_user(
            username='admin',
            email='admin@college.edu',
            password='Admin@123',
            first_name='System',
            last_name='Administrator',
            role=User.Roles.ADMIN,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        self.stdout.write(self.style.SUCCESS(f'✓ Admin: admin / Admin@123\n'))

        # ==================== STAFF ====================
        self.stdout.write(self.style.WARNING('Creating Staff (HOD, Advisor, Warden)...'))
        
        # HOD
        hod = User.objects.create_user(
            username='hod1',
            email='hod1@college.edu',
            password='HOD@123',
            first_name='Dr. Rajesh',
            last_name='Kumar',
            role=User.Roles.HOD,
            department='Computer Science',
            phone_number='9876543210',
            is_active=True,
        )
        self.stdout.write(self.style.SUCCESS(f'  ✓ HOD: hod1 / HOD@123'))

        # Advisor
        advisor = User.objects.create_user(
            username='advisor1',
            email='advisor1@college.edu',
            password='Advisor@123',
            first_name='Prof. Priya',
            last_name='Sharma',
            role=User.Roles.ADVISOR,
            department='Computer Science',
            phone_number='9876543211',
            is_active=True,
        )
        self.stdout.write(self.style.SUCCESS(f'  ✓ Advisor: advisor1 / Advisor@123'))

        # Warden
        warden = User.objects.create_user(
            username='warden1',
            email='warden1@college.edu',
            password='Warden@123',
            first_name='Mr. Suresh',
            last_name='Patel',
            role=User.Roles.WARDEN,
            assigned_hostel='B-Block Boys Hostel',
            assigned_floor='All Floors',
            phone_number='9876543212',
            is_active=True,
        )
        self.stdout.write(self.style.SUCCESS(f'  ✓ Warden: warden1 / Warden@123\n'))

        # ==================== STUDENTS ====================
        self.stdout.write(self.style.WARNING('Creating Students...'))
        
        students_data = [
            {
                'username': 'student1',
                'email': 'student1@college.edu',
                'password': 'Student@123',
                'first_name': 'Narayanan',
                'last_name': 'S',
                'roll_number': 'ES22CS001',
                'room_number': '101',
                'parents_mobile': '9876543300',
            },
            {
                'username': 'student2',
                'email': 'student2@college.edu',
                'password': 'Student@123',
                'first_name': 'Arun',
                'last_name': 'Kumar',
                'roll_number': 'ES22CS002',
                'room_number': '102',
                'parents_mobile': '9876543301',
            },
            {
                'username': 'student3',
                'email': 'student3@college.edu',
                'password': 'Student@123',
                'first_name': 'Priya',
                'last_name': 'Singh',
                'roll_number': 'ES22CS003',
                'room_number': '103',
                'parents_mobile': '9876543302',
            },
            {
                'username': 'student4',
                'email': 'student4@college.edu',
                'password': 'Student@123',
                'first_name': 'Vikram',
                'last_name': 'Patel',
                'roll_number': 'ES22CS004',
                'room_number': '104',
                'parents_mobile': '9876543303',
            },
            {
                'username': 'student5',
                'email': 'student5@college.edu',
                'password': 'Student@123',
                'first_name': 'Anjali',
                'last_name': 'Verma',
                'roll_number': 'ES22CS005',
                'room_number': '105',
                'parents_mobile': '9876543304',
            },
        ]

        students = []
        for data in students_data:
            student = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                role=User.Roles.STUDENT,
                roll_number=data['roll_number'],
                department='Computer Science',
                academic_year='4th Year',
                phone_number='7603818874',
                room_number=data['room_number'],
                hostel_name='B-Block Boys Hostel',
                floor_name='Second Floor',
                parents_mobile=data['parents_mobile'],
                advisor=advisor,
                hod=hod,
                warden=warden,
                is_active=True,
            )
            students.append(student)
            self.stdout.write(self.style.SUCCESS(f'  ✓ {data["first_name"]} {data["last_name"]} ({data["roll_number"]})'))

        self.stdout.write(self.style.SUCCESS('\n'))

        # ==================== SAMPLE REQUESTS ====================
        self.stdout.write(self.style.WARNING('Creating Sample Gate Pass Requests...'))
        
        now = timezone.now()
        gate_passes = [
            {
                'student': students[0],
                'reason': 'Family emergency at home',
                'from_time': now + timedelta(hours=2),
                'to_time': now + timedelta(hours=6),
                'status': RequestStatus.APPROVED,
            },
            {
                'student': students[1],
                'reason': 'Doctor appointment',
                'from_time': now + timedelta(hours=3),
                'to_time': now + timedelta(hours=5),
                'status': RequestStatus.PENDING,
            },
            {
                'student': students[2],
                'reason': 'Grocery shopping',
                'from_time': now + timedelta(days=1),
                'to_time': now + timedelta(days=1, hours=3),
                'status': RequestStatus.APPROVED,
            },
            {
                'student': students[3],
                'reason': 'Business meeting',
                'from_time': now + timedelta(days=1, hours=2),
                'to_time': now + timedelta(days=1, hours=4),
                'status': RequestStatus.REJECTED,
            },
            {
                'student': students[4],
                'reason': 'Tutorial classes',
                'from_time': now + timedelta(hours=4),
                'to_time': now + timedelta(hours=8),
                'status': RequestStatus.PENDING,
            },
        ]

        for idx, gp_data in enumerate(gate_passes, 1):
            gp = GatePassRequest.objects.create(**gp_data)
            status_emoji = '✓' if gp_data['status'] == RequestStatus.APPROVED else '⏳' if gp_data['status'] == RequestStatus.PENDING else '✗'
            self.stdout.write(self.style.SUCCESS(f'  {status_emoji} GP-{gp.id:04d}: {gp_data["student"].get_full_name()} - {gp_data["reason"]}'))

        self.stdout.write(self.style.SUCCESS('\n'))
        self.stdout.write(self.style.WARNING('Creating Sample Leave Requests...'))
        
        leave_requests = [
            # Requests at Advisor stage (pending advisor approval)
            {
                'student': students[0],
                'reason': 'Visit home for Diwali vacation',
                'start_date': (now + timedelta(days=10)).date(),
                'end_date': (now + timedelta(days=15)).date(),
                'advisor_status': RequestStatus.PENDING,
                'hod_status': RequestStatus.PENDING,
                'warden_status': RequestStatus.PENDING,
            },
            # Requests at HOD stage (advisor approved, pending HOD)
            {
                'student': students[1],
                'reason': 'Medical treatment',
                'start_date': (now + timedelta(days=5)).date(),
                'end_date': (now + timedelta(days=7)).date(),
                'advisor_status': RequestStatus.APPROVED,
                'hod_status': RequestStatus.PENDING,
                'warden_status': RequestStatus.PENDING,
            },
            # Requests at Warden stage (advisor and HOD approved, pending warden)
            {
                'student': students[2],
                'reason': 'Family event',
                'start_date': (now + timedelta(days=20)).date(),
                'end_date': (now + timedelta(days=25)).date(),
                'advisor_status': RequestStatus.APPROVED,
                'hod_status': RequestStatus.APPROVED,
                'warden_status': RequestStatus.PENDING,
            },
            {
                'student': students[3],
                'reason': 'Personal work',
                'start_date': (now + timedelta(days=3)).date(),
                'end_date': (now + timedelta(days=4)).date(),
                'advisor_status': RequestStatus.APPROVED,
                'hod_status': RequestStatus.APPROVED,
                'warden_status': RequestStatus.PENDING,
            },
            # Fully approved requests
            {
                'student': students[4],
                'reason': 'Sick leave',
                'start_date': (now + timedelta(days=1)).date(),
                'end_date': (now + timedelta(days=2)).date(),
                'advisor_status': RequestStatus.APPROVED,
                'hod_status': RequestStatus.APPROVED,
                'warden_status': RequestStatus.APPROVED,
            },
            # Rejected request at advisor stage
            {
                'student': students[0],
                'reason': 'Shopping trip',
                'start_date': (now + timedelta(days=30)).date(),
                'end_date': (now + timedelta(days=32)).date(),
                'advisor_status': RequestStatus.REJECTED,
                'hod_status': RequestStatus.PENDING,
                'warden_status': RequestStatus.PENDING,
            },
            # Another pending at warden stage
            {
                'student': students[1],
                'reason': 'Career training workshop',
                'start_date': (now + timedelta(days=15)).date(),
                'end_date': (now + timedelta(days=17)).date(),
                'advisor_status': RequestStatus.APPROVED,
                'hod_status': RequestStatus.APPROVED,
                'warden_status': RequestStatus.PENDING,
            },
        ]

        for idx, lr_data in enumerate(leave_requests, 1):
            lr = LeaveRequest.objects.create(**lr_data)
            warden_status_emoji = '✓' if lr_data['warden_status'] == RequestStatus.APPROVED else '⏳' if lr_data['warden_status'] == RequestStatus.PENDING else '✗'
            self.stdout.write(self.style.SUCCESS(f'  {warden_status_emoji} LV-{lr.id:04d}: {lr_data["student"].get_full_name()} - {lr_data["reason"]}'))

        self.stdout.write(self.style.SUCCESS('\n'))

        # ==================== SUMMARY ====================
        self.stdout.write(self.style.SUCCESS('\n' + '='*50))
        self.stdout.write(self.style.SUCCESS('✓ SEEDING COMPLETE!\n'))
        self.stdout.write(self.style.WARNING('LOGIN CREDENTIALS:'))
        self.stdout.write(f'  Admin:    admin / Admin@123')
        self.stdout.write(f'  HOD:      hod1 / HOD@123')
        self.stdout.write(f'  Advisor:  advisor1 / Advisor@123')
        self.stdout.write(f'  Warden:   warden1 / Warden@123')
        self.stdout.write(f'  Students: student1-5 / Student@123')
        self.stdout.write(self.style.SUCCESS('='*50 + '\n'))
