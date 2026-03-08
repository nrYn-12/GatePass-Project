from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    class Roles(models.TextChoices):
        STUDENT = 'student', 'Student'
        ADVISOR = 'advisor', 'Advisor'
        HOD = 'hod', 'HOD'
        WARDEN = 'warden', 'Warden'
        ADMIN = 'admin', 'Admin'

    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.STUDENT)
    
    # Common fields for all users
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True)
    gmail = models.EmailField(blank=True)
    department = models.CharField(max_length=100, blank=True)
    
    # Student specific fields
    roll_number = models.CharField(max_length=50, blank=True)
    room_number = models.CharField(max_length=20, blank=True)
    hostel_name = models.CharField(max_length=100, blank=True)
    floor_name = models.CharField(max_length=50, blank=True)
    academic_year = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    parents_mobile = models.CharField(max_length=20, blank=True)
    leave_count = models.IntegerField(default=0)
    
    # Relationships
    advisor = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                               related_name='advised_students', limit_choices_to={'role': Roles.ADVISOR})
    hod = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                           related_name='department_students', limit_choices_to={'role': Roles.HOD})
    warden = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                              related_name='hostel_students', limit_choices_to={'role': Roles.WARDEN})
    
    # Warden specific fields
    assigned_hostel = models.CharField(max_length=100, blank=True)
    assigned_floor = models.CharField(max_length=50, blank=True)
    
    # OTP fields for password reset
    otp = models.CharField(max_length=6, blank=True, null=True)
    otp_created_at = models.DateTimeField(blank=True, null=True)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.username

# Create your models here.
