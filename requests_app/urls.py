from django.urls import path
from . import views


urlpatterns = [
    path('gate/new/', views.create_gate_request, name='create_gate_request'),
    path('leave/new/', views.create_leave_request, name='create_leave_request'),
    path('advisor/pending/', views.advisor_pending, name='advisor_pending'),
    path('hod/pending/', views.hod_pending, name='hod_pending'),
    path('warden/gate/', views.warden_gate_pending, name='warden_gate_pending'),
    path('warden/leave/', views.warden_leave_pending, name='warden_leave_pending'),
    path('gate/warden/<int:pk>/action/', views.warden_gate_action, name='warden_gate_action'),
    path('leave/advisor/<int:pk>/action/', views.advisor_leave_action, name='advisor_leave_action'),
    path('leave/hod/<int:pk>/action/', views.hod_leave_action, name='hod_leave_action'),
    path('leave/warden/<int:pk>/action/', views.warden_leave_action, name='warden_leave_action'),
    path('gate/<int:pk>/receipt/', views.gate_receipt_pdf, name='gate_receipt_pdf'),
    path('leave/<int:pk>/receipt/', views.leave_receipt_pdf, name='leave_receipt_pdf'),
    path('qr/leave/<str:token>/', views.verify_leave_qr, name='verify_leave_qr'),
    path('qr/gate/<str:token>/', views.verify_gate_qr, name='verify_gate_qr'),
]

