from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model


class Command(BaseCommand):
    help = 'Seed sample users with fixed passwords for all roles'

    def handle(self, *args, **options):
        User = get_user_model()

        # Admin
        admin_email = 'narayanan1217@gmail.com'
        admin, _ = User.objects.get_or_create(
            username='admin',
            defaults={'email': admin_email, 'role': User.Roles.ADMIN, 'is_staff': True, 'is_superuser': True},
        )
        admin.email = admin_email
        admin.is_staff = True
        admin.is_superuser = True
        admin.role = User.Roles.ADMIN
        admin.set_password('nryn@1217')
        admin.save()
        self.stdout.write(self.style.SUCCESS('Admin ready (username: admin / password: nryn@1217)'))

        # Helper to create or reset user and return instance
        def upsert(username: str, email: str, role: str, password: str, **extra):
            obj, created = User.objects.get_or_create(username=username, defaults={'email': email, 'role': role})
            obj.email = email
            obj.role = role
            for key, value in extra.items():
                setattr(obj, key, value)
            obj.set_password(password)
            obj.save()
            status = 'Created' if created else 'Updated'
            self.stdout.write(self.style.SUCCESS(f"{status} {role}: {username}"))
            return obj

        # Create core staff
        advisor = upsert(
            'advisor1',
            'advisor1@example.com',
            User.Roles.ADVISOR,
            'Advisor@123',
            first_name='Anitha',
            last_name='Prakash',
            department='Computer Science',
            phone_number='9876543201',
        )

        hod = upsert(
            'hod1',
            'hod1@example.com',
            User.Roles.HOD,
            'Esechod@123',
            first_name='Eswaran',
            last_name='S',
            department='Computer Science',
            phone_number='9876543202',
        )

        warden = upsert(
            'warden1',
            'warden1@example.com',
            User.Roles.WARDEN,
            'Warden@123',
            first_name='Kumar',
            last_name='M',
            assigned_hostel='B-Block Boys Hostel',
            assigned_floor='Second Floor',
            phone_number='9876543203',
        )

        # Student linked to staff above
        upsert(
            'student1',
            'student1@example.com',
            User.Roles.STUDENT,
            'Student@123',
            first_name='Narayanan',
            last_name='S',
            roll_number='ES22CS44',
            department='Computer Science',
            academic_year='4th Year',
            phone_number='7603818874',
            parents_mobile='9876543200',
            room_number='27',
            hostel_name='B-Block Boys Hostel',
            floor_name='Second Floor',
            advisor=advisor,
            hod=hod,
            warden=warden,
        )

        self.stdout.write(self.style.SUCCESS('Seeding complete'))

