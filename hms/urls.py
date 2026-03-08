"""
URL configuration for hms project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts import views as accounts_views

urlpatterns = [
    # Admin manage pages - must be BEFORE admin.site.urls to avoid conflicts
    path('admin/manage/students/', accounts_views.admin_manage_students, name='admin_manage_students'),
    path('admin/manage/advisors/', accounts_views.admin_manage_advisors, name='admin_manage_advisors'),
    path('admin/manage/hods/', accounts_views.admin_manage_hods, name='admin_manage_hods'),
    path('admin/manage/wardens/', accounts_views.admin_manage_wardens, name='admin_manage_wardens'),
    path('admin/manage/delete/<int:user_id>/', accounts_views.admin_delete_user, name='admin_delete_user'),
    path('admin/manage/upload/students/', accounts_views.admin_upload_students, name='admin_upload_students'),
    path('admin/manage/upload/staff/<str:role_type>/', accounts_views.admin_upload_staff, name='admin_upload_staff'),
    # Django admin
    path('admin/', admin.site.urls),
    # App URLs
    path('', include('accounts.urls')),
    path('requests/', include('requests_app.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
