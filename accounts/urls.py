from django.urls import path
from . import views


urlpatterns = [
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_router, name='dashboard'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('download-receipts/', views.download_receipts, name='download_receipts'),
    path('leave-history/', views.leave_history, name='leave_history'),
    path('add-student/', views.add_student, name='add_student'),
    path('edit-student/<int:student_id>/', views.edit_student, name='edit_student'),
    path('view-students/', views.view_students, name='view_students'),
    path('view-staff/', views.view_staff, name='view_staff'),
    path('add-staff/', views.add_staff, name='add_staff'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('verify-otp/<int:user_id>/', views.verify_otp, name='verify_otp'),
    path('change-password/<int:user_id>/', views.change_password, name='change_password'),
    path('change-password-logged-in/', views.change_password_logged_in, name='change_password_logged_in'),
    path('student-leave-monitor/', views.warden_leave_monitor, name='warden_leave_monitor'),
]

