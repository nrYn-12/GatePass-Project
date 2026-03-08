from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from .models import User
from django import forms
from requests_app.models import LeaveRequest, GatePassRequest
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
import random
import string
import logging
from django.utils import timezone
from datetime import timedelta
import csv
import io

logger = logging.getLogger(__name__)


def login_view(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        role = request.POST.get('role', '').strip()
        username_or_email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()

        if not username_or_email or not password:
            return render(request, 'accounts/login.html', {'error': 'Email/Username and password are required'})

        # Support login with email or username/roll number
        # First try to find user by email
        user_obj = User.objects.filter(email=username_or_email).first()
        if not user_obj:
            # Try username or roll number
            user_obj = User.objects.filter(username=username_or_email).first()
        if not user_obj:
            # Try roll number for students
            user_obj = User.objects.filter(roll_number=username_or_email).first()

        if user_obj:
            # Authenticate the user with the correct username
            user = authenticate(request, username=user_obj.username, password=password)
            
            if user is not None:
                # Check if user is active
                if not user.is_active:
                    return render(request, 'accounts/login.html', {'error': 'Your account is inactive. Contact administrator.'})
                
                # Check if role matches (if role was selected)
                if role and user.role != role:
                    return render(request, 'accounts/login.html', {'error': f'Invalid role. Your account is {user.get_role_display()}.'})
                
                # Login successful
                login(request, user)
                logger.info(f"User {user.username} logged in successfully")
                return redirect('dashboard')
            else:
                logger.warning(f"Authentication failed for user {user_obj.username}")
                return render(request, 'accounts/login.html', {'error': 'Invalid password'})
        else:
            logger.warning(f"User not found: {username_or_email}")
            return render(request, 'accounts/login.html', {'error': 'User not found'})

    return render(request, 'accounts/login.html')


def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('login')


@login_required
def dashboard_router(request: HttpRequest) -> HttpResponse:
    user: User = request.user  # type: ignore
    role_to_template = {
        User.Roles.STUDENT: 'dashboards/student.html',
        User.Roles.ADVISOR: 'dashboards/advisor.html',
        User.Roles.HOD: 'dashboards/hod.html',
        User.Roles.WARDEN: 'dashboards/warden.html',
        User.Roles.ADMIN: 'dashboards/admin.html',
    }
    template = role_to_template.get(user.role, 'dashboards/student.html')
    return render(request, template, {'user_obj': user})


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        # Include all editable user/profile fields so dynamically-added fields
        # are part of the ModelForm save process and validation.
        fields = [
            'first_name', 'last_name', 'phone_number', 'gmail', 'department', 'profile_image',
            'roll_number', 'room_number', 'hostel_name', 'floor_name', 'academic_year', 'date_of_birth',
            'parents_mobile', 'advisor', 'hod', 'warden', 'assigned_hostel', 'assigned_floor'
        ]
        widgets = {
            'department': forms.TextInput(attrs={'placeholder': 'Department / Programme'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.instance

        for field in self.fields.values():
            existing_classes = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = f'{existing_classes} form-input'.strip()

        if user:
            if user.role == User.Roles.STUDENT:
                self.fields['roll_number'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['room_number'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['hostel_name'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['floor_name'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['academic_year'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['date_of_birth'] = forms.DateField(
                    required=False,
                    widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-input'})
                )
                self.fields['phone_number'] = forms.CharField(required=True, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Student mobile number'}))
                self.fields['parents_mobile'] = forms.CharField(required=True, widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Parent/Guardian mobile number'}))
                self.fields['advisor'] = forms.ModelChoiceField(
                    queryset=User.objects.filter(role=User.Roles.ADVISOR),
                    required=False,
                    widget=forms.Select(attrs={'class': 'form-input'})
                )
                self.fields['hod'] = forms.ModelChoiceField(
                    queryset=User.objects.filter(role=User.Roles.HOD),
                    required=False,
                    widget=forms.Select(attrs={'class': 'form-input'})
                )
                self.fields['warden'] = forms.ModelChoiceField(
                    queryset=User.objects.filter(role=User.Roles.WARDEN),
                    required=False,
                    widget=forms.Select(attrs={'class': 'form-input'})
                )
            elif user.role == User.Roles.WARDEN:
                self.fields['assigned_hostel'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
                self.fields['assigned_floor'] = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-input'}))
            elif user.role == User.Roles.ADVISOR:
                self.fields['department'].required = True
            elif user.role == User.Roles.HOD:
                self.fields['department'].required = True


@login_required
def edit_profile(request: HttpRequest) -> HttpResponse:
    user: User = request.user  # type: ignore
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile details updated successfully.')
            return redirect('edit_profile')
        else:
            # Surface validation errors so users know why fields didn't save
            errors = form.errors.as_json() if hasattr(form.errors, 'as_json') else str(form.errors)
            logger.debug('Profile form errors: %s', errors)
            messages.error(request, 'Failed to save profile. Please fix the highlighted fields.')
            # Attach field errors for developer/debugging (visible in messages)
            messages.error(request, errors)
    else:
        form = ProfileForm(instance=user)

    # Hardcoded lists for hostel/room/floor dropdowns
    hostels = ['Diamond', 'Blue Sapphire', 'Emerald', 'Pearl', 'Ruby']
    floors = ['0', '1', '2', '3', '4']
    rooms = [str(i) for i in range(1, 301)]

    return render(request, 'accounts/profile_edit.html', {
        'form': form,
        'user_obj': user,
        'hostels': hostels,
        'floors': floors,
        'rooms': rooms,
    })


# --- Admin manage pages (simplified) ---
from django.contrib.admin.views.decorators import staff_member_required
from django.urls import reverse


@login_required
@staff_member_required
def admin_manage_students(request):
    students = User.objects.filter(role=User.Roles.STUDENT).order_by('roll_number', 'username')
    search_query = request.GET.get('search', '')
    if search_query:
        students = students.filter(
            roll_number__icontains=search_query
        ) | students.filter(
            username__icontains=search_query
        ) | students.filter(
            first_name__icontains=search_query
        ) | students.filter(
            last_name__icontains=search_query
        )
    return render(request, 'admin_manage/students.html', { 
        'user_obj': request.user, 
        'students': students,
        'search_query': search_query
    })


@login_required
@staff_member_required
def admin_manage_advisors(request):
    advisors = User.objects.filter(role=User.Roles.ADVISOR).order_by('username')
    search_query = request.GET.get('search', '')
    if search_query:
        advisors = advisors.filter(
            username__icontains=search_query
        ) | advisors.filter(
            email__icontains=search_query
        ) | advisors.filter(
            first_name__icontains=search_query
        ) | advisors.filter(
            last_name__icontains=search_query
        ) | advisors.filter(
            department__icontains=search_query
        )
    return render(request, 'admin_manage/advisors.html', { 
        'user_obj': request.user, 
        'advisors': advisors,
        'search_query': search_query
    })


@login_required
@staff_member_required
def admin_manage_hods(request):
    hods = User.objects.filter(role=User.Roles.HOD).order_by('username')
    search_query = request.GET.get('search', '')
    if search_query:
        hods = hods.filter(
            username__icontains=search_query
        ) | hods.filter(
            email__icontains=search_query
        ) | hods.filter(
            first_name__icontains=search_query
        ) | hods.filter(
            last_name__icontains=search_query
        ) | hods.filter(
            department__icontains=search_query
        )
    return render(request, 'admin_manage/hods.html', { 
        'user_obj': request.user, 
        'hods': hods,
        'search_query': search_query
    })


@login_required
@staff_member_required
def admin_manage_wardens(request):
    wardens = User.objects.filter(role=User.Roles.WARDEN).order_by('username')
    search_query = request.GET.get('search', '')
    if search_query:
        wardens = wardens.filter(
            username__icontains=search_query
        ) | wardens.filter(
            email__icontains=search_query
        ) | wardens.filter(
            first_name__icontains=search_query
        ) | wardens.filter(
            last_name__icontains=search_query
        ) | wardens.filter(
            assigned_hostel__icontains=search_query
        )
    return render(request, 'admin_manage/wardens.html', { 
        'user_obj': request.user, 
        'wardens': wardens,
        'search_query': search_query
    })


@login_required
@staff_member_required
def admin_delete_user(request, user_id):
    """Delete user from admin manage pages"""
    if request.method == 'POST':
        try:
            user = get_object_or_404(User, id=user_id)
            role = user.role
            username = user.username
            user.delete()
            messages.success(request, f'{role.title()} "{username}" deleted successfully.')
        except Exception as e:
            messages.error(request, f'Error deleting user: {str(e)}')
    
    # Redirect back based on role
    if 'student' in request.META.get('HTTP_REFERER', ''):
        return redirect('admin_manage_students')
    elif 'advisor' in request.META.get('HTTP_REFERER', ''):
        return redirect('admin_manage_advisors')
    elif 'hod' in request.META.get('HTTP_REFERER', ''):
        return redirect('admin_manage_hods')
    elif 'warden' in request.META.get('HTTP_REFERER', ''):
        return redirect('admin_manage_wardens')
    return redirect('dashboard')


@login_required
@staff_member_required
def admin_upload_students(request):
    """Upload students from CSV file"""
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Please upload a CSV file.')
            return redirect('admin_manage_students')
        
        try:
            decoded_file = csv_file.read().decode('utf-8')
            io_string = io.StringIO(decoded_file)
            reader = csv.DictReader(io_string)
            
            created_count = 0
            error_count = 0
            errors = []
            
            for row in reader:
                try:
                    username = row.get('username', '').strip()
                    email = row.get('email', '').strip()
                    first_name = row.get('first_name', '').strip()
                    last_name = row.get('last_name', '').strip()
                    roll_number = row.get('roll_number', '').strip()
                    department = row.get('department', '').strip()
                    academic_year = row.get('academic_year', '').strip()
                    phone_number = row.get('phone_number', '').strip()
                    parents_mobile = row.get('parents_mobile', '').strip()
                    room_number = row.get('room_number', '').strip()
                    hostel_name = row.get('hostel_name', '').strip()
                    floor_name = row.get('floor_name', '').strip()
                    
                    if not username or not email:
                        error_count += 1
                        errors.append(f"Row missing username or email")
                        continue
                    
                    if User.objects.filter(username=username).exists():
                        error_count += 1
                        errors.append(f"Username '{username}' already exists")
                        continue
                    
                    if User.objects.filter(email=email).exists():
                        error_count += 1
                        errors.append(f"Email '{email}' already exists")
                        continue
                    
                    advisor = None
                    hod = None
                    warden = None
                    
                    advisor_username = row.get('advisor', '').strip()
                    if advisor_username:
                        advisor = User.objects.filter(username=advisor_username, role=User.Roles.ADVISOR).first()
                    
                    hod_username = row.get('hod', '').strip()
                    if hod_username:
                        hod = User.objects.filter(username=hod_username, role=User.Roles.HOD).first()
                    
                    warden_username = row.get('warden', '').strip()
                    if warden_username:
                        warden = User.objects.filter(username=warden_username, role=User.Roles.WARDEN).first()
                    
                    student = User.objects.create_user(
                        username=username,
                        email=email,
                        first_name=first_name,
                        last_name=last_name,
                        role=User.Roles.STUDENT,
                        roll_number=roll_number,
                        department=department,
                        academic_year=academic_year,
                        phone_number=phone_number,
                        parents_mobile=parents_mobile,
                        room_number=room_number,
                        hostel_name=hostel_name,
                        floor_name=floor_name,
                        advisor=advisor,
                        hod=hod,
                        warden=warden,
                    )
                    student.gmail = email
                    student.set_password('Student@123')
                    student.save()
                    created_count += 1
                except Exception as e:
                    error_count += 1
                    errors.append(f"Error: {str(e)}")
            
            if created_count > 0:
                messages.success(request, f'Successfully created {created_count} student(s)!')
            if error_count > 0:
                messages.warning(request, f'{error_count} error(s) occurred.')
                for error in errors[:10]:
                    print(f"CSV Error: {error}")
        except Exception as e:
            messages.error(request, f'Error processing CSV: {str(e)}')
    
    return redirect('admin_manage_students')


@login_required
@staff_member_required
def admin_upload_staff(request, role_type):
    """Upload staff (advisors/HODs/wardens) from CSV file"""
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Please upload a CSV file.')
            return redirect(f'admin_manage_{role_type}s')
        
        try:
            decoded_file = csv_file.read().decode('utf-8')
            io_string = io.StringIO(decoded_file)
            reader = csv.DictReader(io_string)
            
            created_count = 0
            error_count = 0
            errors = []
            
            role_map = {
                'advisor': User.Roles.ADVISOR,
                'hod': User.Roles.HOD,
                'warden': User.Roles.WARDEN,
            }
            target_role = role_map.get(role_type, User.Roles.ADVISOR)
            
            for row in reader:
                try:
                    username = row.get('username', '').strip()
                    email = row.get('email', '').strip()
                    first_name = row.get('first_name', '').strip()
                    last_name = row.get('last_name', '').strip()
                    department = row.get('department', '').strip()
                    phone_number = row.get('phone_number', '').strip()
                    
                    if not username or not email:
                        error_count += 1
                        continue
                    
                    if User.objects.filter(username=username).exists() or User.objects.filter(email=email).exists():
                        error_count += 1
                        continue
                    
                    staff = User.objects.create_user(
                        username=username,
                        email=email,
                        first_name=first_name,
                        last_name=last_name,
                        role=target_role,
                        department=department,
                        phone_number=phone_number,
                    )
                    
                    if target_role == User.Roles.WARDEN:
                        staff.assigned_hostel = row.get('assigned_hostel', '').strip()
                        staff.assigned_floor = row.get('assigned_floor', '').strip()
                    
                    default_password = f"{target_role.title()}@123"
                    staff.set_password(default_password)
                    staff.save()
                    created_count += 1
                except Exception as e:
                    error_count += 1
                    errors.append(str(e))
            
            if created_count > 0:
                messages.success(request, f'Successfully created {created_count} {role_type}(s)!')
            if error_count > 0:
                messages.warning(request, f'{error_count} error(s) occurred.')
        except Exception as e:
            messages.error(request, f'Error processing CSV: {str(e)}')
    
    redirect_map = {
        'advisor': 'admin_manage_advisors',
        'hod': 'admin_manage_hods',
        'warden': 'admin_manage_wardens',
    }
    return redirect(redirect_map.get(role_type, 'dashboard'))

@login_required
def download_receipts(request: HttpRequest) -> HttpResponse:
    """View for students to download their approved receipts"""
    user: User = request.user  # type: ignore
    if user.role != User.Roles.STUDENT:
        return redirect('dashboard')
    
    # Get approved gate pass and leave requests with QR codes
    # Filter for qr_image that is not null AND not empty string
    gate_receipts = GatePassRequest.objects.filter(
        student=user, 
        status='approved'
    ).exclude(qr_image='').exclude(qr_image__isnull=True)
    
    leave_receipts = LeaveRequest.objects.filter(
        student=user, 
        warden_status='approved'
    ).exclude(qr_image='').exclude(qr_image__isnull=True)
    
    return render(request, 'accounts/download_receipts.html', {
        'user_obj': user,
        'gate_receipts': gate_receipts,
        'leave_receipts': leave_receipts
    })


@login_required
def leave_history(request: HttpRequest) -> HttpResponse:
    """View for students to see their leave request history"""
    user: User = request.user  # type: ignore
    if user.role != User.Roles.STUDENT:
        return redirect('dashboard')
    
    leave_requests = LeaveRequest.objects.filter(student=user).order_by('-created_at')
    
    return render(request, 'accounts/leave_history.html', {
        'user_obj': user,
        'leave_requests': leave_requests
    })


@login_required
def add_student(request: HttpRequest) -> HttpResponse:
    """View for advisors, HODs, wardens, and admins to add new students"""
    user: User = request.user  # type: ignore
    if user.role not in [User.Roles.ADVISOR, User.Roles.HOD, User.Roles.WARDEN, User.Roles.ADMIN]:
        messages.error(request, 'You do not have permission to add students.')
        return redirect('dashboard')
    
    advisors = User.objects.filter(role=User.Roles.ADVISOR).order_by('first_name', 'last_name')
    hods = User.objects.filter(role=User.Roles.HOD).order_by('first_name', 'last_name')
    wardens = User.objects.filter(role=User.Roles.WARDEN).order_by('first_name', 'last_name')

    # Hardcoded lists for hostel/room/floor dropdowns
    hostels = ['Diamond', 'Blue Sapphire', 'Emerald', 'Pearl', 'Ruby']
    floors = ['0', '1', '2', '3', '4']
    rooms = [str(i) for i in range(1, 301)]

    error_message = None
    
    if request.method == 'POST':
        # Create new student
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        roll_number = request.POST.get('roll_number')
        department = request.POST.get('department')
        academic_year = request.POST.get('academic_year')
        phone_number = request.POST.get('phone_number')
        parents_mobile = request.POST.get('parents_mobile')
        room_number = request.POST.get('room_number')
        hostel_name = request.POST.get('hostel_name')
        floor_name = request.POST.get('floor_name')
        advisor_id = request.POST.get('advisor')
        hod_id = request.POST.get('hod')
        warden_id = request.POST.get('warden')
        
        try:
            # Validate required phone number fields for students
            if not phone_number or not phone_number.strip():
                error_message = "Phone number is required."
            elif not parents_mobile or not parents_mobile.strip():
                error_message = "Parents' mobile number is required."
            # Check if username already exists
            elif User.objects.filter(username=username).exists():
                error_message = f"Username '{username}' already exists. Please choose a different username."
            elif User.objects.filter(email=email).exists():
                error_message = f"Email '{email}' already exists. Please use a different email."
            else:
                advisor = None
                hod = None
                warden = None

                if advisor_id:
                    advisor = User.objects.filter(id=advisor_id, role=User.Roles.ADVISOR).first()
                elif user.role == User.Roles.ADVISOR:
                    advisor = user

                if hod_id:
                    hod = User.objects.filter(id=hod_id, role=User.Roles.HOD).first()
                elif user.role == User.Roles.HOD:
                    hod = user

                if warden_id:
                    warden = User.objects.filter(id=warden_id, role=User.Roles.WARDEN).first()
                elif user.role == User.Roles.WARDEN:
                    warden = user

                student = User.objects.create_user(
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=User.Roles.STUDENT,
                    roll_number=roll_number,
                    department=department,
                    academic_year=academic_year,
                    phone_number=phone_number,
                    parents_mobile=parents_mobile,
                    room_number=room_number,
                    hostel_name=hostel_name,
                    floor_name=floor_name,
                    advisor=advisor,
                    hod=hod,
                    warden=warden,
                )
                student.gmail = email
                student.set_password('Student@123')
                student.save()

                messages.success(request, f"Student '{student.get_full_name()}' added successfully! Default password is Student@123.")
                # Redirect based on user role
                if user.role == User.Roles.ADMIN:
                    return redirect('admin_manage_students')
                return redirect('view_students')
        except Exception as e:
            error_message = f"Error creating student: {str(e)}"
    
    return render(request, 'accounts/add_student.html', {
        'user_obj': user,
        'error_message': error_message,
        'advisors': advisors,
        'hods': hods,
        'wardens': wardens,
        'hostels': hostels,
        'floors': floors,
        'rooms': rooms,
    })


@login_required
def view_students(request: HttpRequest) -> HttpResponse:
    """View for advisors, HODs, and wardens to see their students"""
    user: User = request.user  # type: ignore
    if user.role not in [User.Roles.ADVISOR, User.Roles.HOD, User.Roles.WARDEN]:
        return redirect('dashboard')
    
    if user.role == User.Roles.ADVISOR:
        students = user.advised_students.all()
    elif user.role == User.Roles.HOD:
        students = user.department_students.all()
    else:  # WARDEN
        students = user.hostel_students.all()
    
    return render(request, 'accounts/view_students.html', {
        'user_obj': user,
        'students': students
    })


@login_required
def edit_student(request: HttpRequest, student_id: int) -> HttpResponse:
    """View for editing student details"""
    user: User = request.user  # type: ignore
    if user.role not in [User.Roles.ADVISOR, User.Roles.HOD, User.Roles.WARDEN, User.Roles.ADMIN]:
        return redirect('dashboard')
    
    student = get_object_or_404(User, id=student_id, role=User.Roles.STUDENT)
    error_message = None
    success_message = None
    
    if request.method == 'POST':
        try:
            # Get phone number fields
            phone_number = request.POST.get('phone_number', '').strip()
            parents_mobile = request.POST.get('parents_mobile', '').strip()
            
            # Validate required phone number fields for students
            if not phone_number:
                error_message = "Phone number is required."
            elif not parents_mobile:
                error_message = "Parents' mobile number is required."
            else:
                # Update student details
                student.first_name = request.POST.get('first_name', student.first_name)
                student.last_name = request.POST.get('last_name', student.last_name)
                student.email = request.POST.get('email', student.email)
                student.phone_number = phone_number
                student.gmail = request.POST.get('gmail', student.gmail)
                student.department = request.POST.get('department', student.department)
                student.roll_number = request.POST.get('roll_number', student.roll_number)
                student.academic_year = request.POST.get('academic_year', student.academic_year)
                student.room_number = request.POST.get('room_number', student.room_number)
                student.hostel_name = request.POST.get('hostel_name', student.hostel_name)
                student.floor_name = request.POST.get('floor_name', student.floor_name)
                student.parents_mobile = parents_mobile
                
                # Update relationships
                advisor_id = request.POST.get('advisor')
                if advisor_id:
                    student.advisor = User.objects.get(id=advisor_id) if advisor_id else None
                
                hod_id = request.POST.get('hod')
                if hod_id:
                    student.hod = User.objects.get(id=hod_id) if hod_id else None
                    
                warden_id = request.POST.get('warden')
                if warden_id:
                    student.warden = User.objects.get(id=warden_id) if warden_id else None
                
                student.save()
                success_message = f"Student '{student.get_full_name()}' updated successfully!"
            
        except Exception as e:
            error_message = f"Error updating student: {str(e)}"
    
    # Get available advisors, HODs, and wardens for dropdowns
    advisors = User.objects.filter(role=User.Roles.ADVISOR)
    hods = User.objects.filter(role=User.Roles.HOD)
    wardens = User.objects.filter(role=User.Roles.WARDEN)

    # Hardcoded lists for hostel/room/floor dropdowns
    hostels = ['Diamond', 'Blue Sapphire', 'Emerald', 'Pearl', 'Ruby']
    floors = ['0', '1', '2', '3', '4']
    rooms = [str(i) for i in range(1, 301)]
    
    return render(request, 'accounts/edit_student.html', {
        'user_obj': user,
        'student': student,
        'advisors': advisors,
        'hods': hods,
        'wardens': wardens,
        'error_message': error_message,
        'success_message': success_message,
        'hostels': hostels,
        'floors': floors,
        'rooms': rooms,
    })


@login_required
def view_staff(request: HttpRequest) -> HttpResponse:
    """View for HODs/Admins to see staff directory"""
    user: User = request.user  # type: ignore
    if user.role not in [User.Roles.HOD, User.Roles.ADMIN]:
        return redirect('dashboard')

    advisors = User.objects.filter(role=User.Roles.ADVISOR)
    wardens = User.objects.filter(role=User.Roles.WARDEN)
    hods = User.objects.filter(role=User.Roles.HOD)

    if user.role == User.Roles.HOD and user.department:
        advisors = advisors.filter(department=user.department)
        wardens = wardens.filter(department=user.department)

    return render(request, 'accounts/view_staff.html', {
        'user_obj': user,
        'advisors': advisors,
        'wardens': wardens,
        'hods': hods,
    })


@login_required
def add_staff(request: HttpRequest) -> HttpResponse:
    """View for HODs and Admins to add new staff (advisors, HODs, wardens)"""
    user: User = request.user  # type: ignore
    if user.role not in [User.Roles.HOD, User.Roles.ADMIN]:
        messages.error(request, 'You do not have permission to add staff.')
        return redirect('dashboard')
    
    error_message = None
    
    # Static lists for form dropdowns
    departments = ['CSE', 'IT', 'AI&DS', 'ECE', 'EEE', 'MECH-TAM', 'MECH-ENG', 'M-TECH', 'BME', 'AGRI', 'CIVIL', 'AI&ML', 'CSE-CYBER', 'CSE-IOT', 'CSD', 'BIO-TECH']
    hostels = ['Diamond', 'Blue Sapphire', 'Emerald', 'Pearl', 'Ruby']
    floors = ['0', '1', '2', '3', '4']
    rooms = [str(i) for i in range(1, 301)]  # Rooms 1-300
    
    if request.method == 'POST':
        try:
            role = request.POST.get('role')
            username = request.POST.get('username')
            email = request.POST.get('email')
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            department = request.POST.get('department')
            phone_number = request.POST.get('phone_number')
            
            # Check if username already exists
            if User.objects.filter(username=username).exists():
                error_message = f"Username '{username}' already exists. Please choose a different username."
            elif User.objects.filter(email=email).exists():
                error_message = f"Email '{email}' already exists. Please use a different email."
            else:
                staff_member = User.objects.create_user(
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    department=department,
                    phone_number=phone_number,
                )
                
                if role == User.Roles.WARDEN:
                    staff_member.assigned_hostel = request.POST.get('assigned_hostel', '')
                    staff_member.assigned_floor = request.POST.get('assigned_floor', '')
                
                default_passwords = {
                    User.Roles.ADVISOR: 'Advisor@123',
                    User.Roles.HOD: 'Esechod@123',
                    User.Roles.WARDEN: 'Warden@123',
                }
                staff_member.set_password(default_passwords.get(role, 'Staff@123'))
                staff_member.save()
                
                messages.success(
                    request,
                    f"Staff member '{staff_member.get_full_name()}' added successfully! "
                    f"Default password: {default_passwords.get(role, 'Staff@123')}"
                )
                # Redirect based on user role and staff role
                if user.role == User.Roles.ADMIN:
                    if role == User.Roles.ADVISOR:
                        return redirect('admin_manage_advisors')
                    elif role == User.Roles.HOD:
                        return redirect('admin_manage_hods')
                    elif role == User.Roles.WARDEN:
                        return redirect('admin_manage_wardens')
                return redirect('view_staff')
        except Exception as e:
            error_message = f"Error creating staff member: {str(e)}"
    
    return render(request, 'accounts/add_staff.html', {
        'user_obj': user,
        'error_message': error_message,
        'departments': departments,
        'hostels': hostels,
        'floors': floors,
        'rooms': rooms,
    })

def forgot_password(request: HttpRequest) -> HttpResponse:
    """View for forgot password with OTP verification"""
    if request.method == 'POST':
        email = request.POST.get('email')
        if not email:
            messages.error(request, 'Please enter your email address.')
            return render(request, 'accounts/forgot_password.html')
        
        try:
            # Handle multiple users with same email by getting the first one
            users = User.objects.filter(email=email)
            if users.exists():
                user = users.first()  # Get the first user with this email
                # Generate OTP
                otp = ''.join(random.choices(string.digits, k=6))
                user.otp = otp
                user.otp_created_at = timezone.now()
                user.save()
                
                # Check email configuration
                email_backend = getattr(settings, 'EMAIL_BACKEND', '')
                email_host_user = getattr(settings, 'EMAIL_HOST_USER', '')
                email_host_password = getattr(settings, 'EMAIL_HOST_PASSWORD', '')
                
                # If email is not configured, show helpful error
                if 'console' in email_backend.lower() or not email_host_user or not email_host_password:
                    error_msg = (
                        'Email is not configured. Please set up email credentials in your .env file.\n'
                        'Required variables: EMAIL_HOST_USER, EMAIL_HOST_PASSWORD\n'
                        'See EMAIL_SETUP.md for instructions.'
                    )
                    logger.error(error_msg)
                    messages.error(request, error_msg)
                    return render(request, 'accounts/forgot_password.html')
                
                # Send OTP via email
                email_sent = False
                try:
                    result = send_mail(
                        'Password Reset OTP - HMS',
                        f'Your OTP for password reset is: {otp}\n\nThis OTP is valid for 10 minutes.\n\nIf you did not request this, please ignore this email.',
                        settings.DEFAULT_FROM_EMAIL,
                        [email],
                        fail_silently=False,  # Raise exception if email fails
                    )
                    email_sent = True
                    logger.info(f'OTP email sent successfully to {email}. Result: {result}')
                except Exception as email_error:
                    # Log the detailed error
                    error_details = str(email_error)
                    logger.error(f'Failed to send email to {email}: {error_details}')
                    
                    # Provide user-friendly error messages
                    if 'authentication failed' in error_details.lower() or '535' in error_details:
                        error_msg = (
                            'Email authentication failed. Please check:\n'
                            '1. Your EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in .env file\n'
                            '2. For Gmail: Use an App Password (not your regular password)\n'
                            '3. Make sure 2-Step Verification is enabled for Gmail'
                        )
                    elif 'connection' in error_details.lower() or 'timeout' in error_details.lower():
                        error_msg = (
                            'Could not connect to email server. Please check:\n'
                            '1. Your internet connection\n'
                            '2. EMAIL_HOST and EMAIL_PORT settings\n'
                            '3. Firewall settings'
                        )
                    else:
                        error_msg = f'Failed to send email: {error_details}'
                    
                    messages.error(request, error_msg)
                    return render(request, 'accounts/forgot_password.html')
                
                if email_sent:
                    messages.success(request, f'OTP has been sent to your email address ({email}). Please check your inbox and spam folder.')
                    return redirect('verify_otp', user_id=user.id)
            else:
                messages.error(request, 'No account found with this email address.')
        except Exception as e:
            logger.error(f'Unexpected error in forgot_password: {str(e)}', exc_info=True)
            messages.error(request, f'An error occurred: {str(e)}')
    
    return render(request, 'accounts/forgot_password.html')


def verify_otp(request: HttpRequest, user_id: int) -> HttpResponse:
    """View for OTP verification"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        otp = request.POST.get('otp')
        if user.otp == otp:
            # Check if OTP is not expired (10 minutes)
            if timezone.now() - user.otp_created_at < timedelta(minutes=10):
                return redirect('change_password', user_id=user.id)
            else:
                messages.error(request, 'OTP has expired. Please request a new one.')
        else:
            messages.error(request, 'Invalid OTP. Please try again.')
    
    return render(request, 'accounts/verify_otp.html', {
        'user': user,
    })


def change_password(request: HttpRequest, user_id: int) -> HttpResponse:
    """View for changing password after OTP verification"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        
        # Validate password strength
        if len(password1) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        elif not any(c.isupper() for c in password1):
            messages.error(request, 'Password must contain at least one uppercase letter.')
        elif not any(c.islower() for c in password1):
            messages.error(request, 'Password must contain at least one lowercase letter.')
        elif not any(c.isdigit() for c in password1):
            messages.error(request, 'Password must contain at least one number.')
        elif password1 != password2:
            messages.error(request, 'Passwords do not match.')
        else:
            user.set_password(password1)
            user.otp = None  # Clear OTP
            user.save()
            messages.success(request, 'Password changed successfully! Please login with your new password.')
            return redirect('login')
    
    return render(request, 'accounts/change_password.html', {'user': user})


@login_required
def change_password_logged_in(request: HttpRequest) -> HttpResponse:
    """View for changing password when logged in"""
    user = request.user
    
    if request.method == 'POST':
        current_password = request.POST.get('current_password')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        
        # Verify current password
        if not user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
        elif len(password1) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        elif not any(c.isupper() for c in password1):
            messages.error(request, 'Password must contain at least one uppercase letter.')
        elif not any(c.islower() for c in password1):
            messages.error(request, 'Password must contain at least one lowercase letter.')
        elif not any(c.isdigit() for c in password1):
            messages.error(request, 'Password must contain at least one number.')
        elif password1 != password2:
            messages.error(request, 'Passwords do not match.')
        else:
            user.set_password(password1)
            user.save()
            messages.success(request, 'Password changed successfully!')
            return redirect('dashboard')
    
    return render(request, 'accounts/change_password_logged_in.html', {'user_obj': user})

# Create your views here.
from django.db.models import Count, Q
from django.utils import timezone
from requests_app.models import RequestStatus

@login_required
def warden_leave_monitor(request: HttpRequest) -> HttpResponse:
    """View for Wardens to monitor student overall leave counts"""
    user: User = request.user  # type: ignore
    if user.role != User.Roles.WARDEN:
        messages.error(request, 'You do not have permission to view the Student Leave Monitor.')
        return redirect('dashboard')
    
    # Get current month and year
    now = timezone.now()
    current_month = now.month
    current_year = now.year
    
    # Get all students assigned to this warden
    # Rule 1 & 3: Separate Monthly calculation logic relying strictly on LeaveRequest instances 
    # Rule 2: Count Increase on FINAL APPROVAL using +1 per request explicitly
    # Rule 4: Gate Pass Exclusion (GatePass uses separate model entirely; only related_name='leave_requests' accessed)
    students_qs = user.hostel_students.prefetch_related('leave_requests')
    
    # Evaluate queryset to a list to inject dynamic properties
    students = list(students_qs)
    
    for s in students:
        # Filter related leaves natively in python to avoid N+1 querying while computing math safely
        all_approved = [
            l for l in s.leave_requests.all()
            if l.warden_status == RequestStatus.APPROVED
        ]
        s.total_approved_leaves = sum(max(1, (l.end_date - l.start_date).days + 1) for l in all_approved)
        
        monthly_leaves = [
            l for l in all_approved
            if l.start_date.month == current_month
            and l.start_date.year == current_year
        ]
        s.leaves_this_month = sum(max(1, (l.end_date - l.start_date).days + 1) for l in monthly_leaves)
        
    students.sort(key=lambda x: x.total_approved_leaves, reverse=True)
    
    # Optional filtering
    department = request.GET.get('department')
    if department:
        students = students.filter(department__icontains=department)
        
    academic_year = request.GET.get('academic_year')
    if academic_year:
        students = students.filter(academic_year__icontains=academic_year)
    
    # Find active departments/years for the filter dropdowns
    departments = user.hostel_students.values_list('department', flat=True).distinct()
    departments = [d for d in departments if d]
    
    years = user.hostel_students.values_list('academic_year', flat=True).distinct()
    years = [y for y in years if y]

    return render(request, 'dashboards/warden_leave_monitor.html', {
        'user_obj': user,
        'students': students,
        'departments': departments,
        'years': years,
        'selected_dept': department,
        'selected_year': academic_year,
        'current_month_name': now.strftime('%B'),
    })
