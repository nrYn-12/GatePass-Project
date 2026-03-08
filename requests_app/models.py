from django.db import models
from django.conf import settings
from django.utils import timezone


class RequestStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'


class GatePassRequest(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='gate_requests')
    reason = models.CharField(max_length=255)
    from_time = models.DateTimeField()
    to_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    warden_comment = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    qr_image = models.ImageField(upload_to='receipts/', null=True, blank=True)

    def __str__(self) -> str:
        return f"GatePass {self.id} - {self.student} - {self.status}"


class LeaveRequest(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='leave_requests')
    reason = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    advisor_status = models.CharField(max_length=20, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    hod_status = models.CharField(max_length=20, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    warden_status = models.CharField(max_length=20, choices=RequestStatus.choices, default=RequestStatus.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    qr_image = models.ImageField(upload_to='receipts/', null=True, blank=True)

    def is_fully_approved(self) -> bool:
        return self.advisor_status == self.hod_status == self.warden_status == RequestStatus.APPROVED

    def __str__(self) -> str:
        return f"Leave {self.id} - {self.student}"

# Create your models here.
