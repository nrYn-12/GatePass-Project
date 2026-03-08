from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import User

class Command(BaseCommand):
    help = 'Create sample data for testing the HMS system'

    def handle(self, *args, **options):
        # Create sample HOD
        hod, created = User.objects.get_or_create(
            username='hod_ece',
            defaults={
                'email': 'hod.ece@college.edu',
                'first_name': 'Dr. Rajesh',
                'last_name': 'Kumar',
                'role': User.Roles.HOD,
                'department': 'ECE',
                'phone_number': '9876543210',
                'gmail': 'hod.ece@college.edu',
            }
        )
        if created:
            hod.set_password('password123')
            hod.save()
            self.stdout.write(self.style.SUCCESS('Created HOD: Dr. Rajesh Kumar'))

        # Create sample Advisor
        advisor, created = User.objects.get_or_create(
            username='advisor_ece',
            defaults={
                'email': 'advisor.ece@college.edu',
                'first_name': 'Prof. Priya',
                'last_name': 'Sharma',
                'role': User.Roles.ADVISOR,
                'department': 'ECE',
                'phone_number': '9876543211',
                'gmail': 'advisor.ece@college.edu',
            }
        )
        if created:
            advisor.set_password('password123')
            advisor.save()
            self.stdout.write(self.style.SUCCESS('Created Advisor: Prof. Priya Sharma'))

        # Create sample Warden
        warden, created = User.objects.get_or_create(
            username='warden_bblock',
            defaults={
                'email': 'warden.bblock@college.edu',
                'first_name': 'Mr. Suresh',
                'last_name': 'Patel',
                'role': User.Roles.WARDEN,
                'department': 'Hostel Management',
                'phone_number': '9876543212',
                'gmail': 'warden.bblock@college.edu',
                'assigned_hostel': 'B-Block Boys Hostel',
                'assigned_floor': 'All Floors',
            }
        )
        if created:
            warden.set_password('password123')
            warden.save()
            self.stdout.write(self.style.SUCCESS('Created Warden: Mr. Suresh Patel'))

        # Create sample Student
        student, created = User.objects.get_or_create(
            username='student001',
            defaults={
                'email': 'student001@college.edu',
                'first_name': 'NARAYANAN',
                'last_name': 'E',
                'role': User.Roles.STUDENT,
                'roll_number': '21EC001',
                'department': 'ECE',
                'academic_year': '4th Year',
                'phone_number': '7603818874',
                'gmail': 'student001@college.edu',
                'room_number': '81',
                'hostel_name': 'B-Block Boys Hostel',
                'floor_name': 'Second Floor',
                'parents_mobile': '9876543213',
                'advisor': advisor,
                'hod': hod,
                'warden': warden,
            }
        )
        if created:
            student.set_password('password123')
            student.save()
            self.stdout.write(self.style.SUCCESS('Created Student: NARAYANAN E'))

        # Create Admin user
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@college.edu',
                'first_name': 'System',
                'last_name': 'Administrator',
                'role': User.Roles.ADMIN,
                'department': 'IT',
                'phone_number': '9876543214',
                'gmail': 'admin@college.edu',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin.set_password('admin123')
            admin.save()
            self.stdout.write(self.style.SUCCESS('Created Admin: System Administrator'))

        self.stdout.write(
            self.style.SUCCESS('\nSample data created successfully!')
        )
        self.stdout.write(
            self.style.WARNING('\nLogin credentials:')
        )
        self.stdout.write('Student: student001 / password123')
        self.stdout.write('Advisor: advisor_ece / password123')
        self.stdout.write('HOD: hod_ece / password123')
        self.stdout.write('Warden: warden_bblock / password123')
        self.stdout.write('Admin: admin / admin123')
