from django.urls import path, re_path
from .admin_dev import dev_admin_login, dev_admin_logout, dev_admin_page
from .views import (available_tests, combined_score, score_detail, task_detail, task_image, submit_response,
                    create_managed_test, managed_tests, update_managed_test)

urlpatterns = [
    path('writing/admin/', dev_admin_page),
    path('writing/admin', dev_admin_page),
    path('api/dev-admin/login/', dev_admin_login),
    path('api/dev-admin/logout/', dev_admin_logout),
    path('api/tests/', available_tests),
    path('api/tasks/<int:task_number>/', task_detail),
    path('api/responses/', submit_response),
    path('api/scores/combined/', combined_score),
    path('api/scores/<int:task_number>/', score_detail),
    re_path(r'^api/task-images/(?P<filename>[^/]+)/$', task_image),
    path('api/admin/tests/', managed_tests),
    path('api/admin/tests/create/', create_managed_test),
    path('api/admin/tests/<int:test_id>/<str:action>/', update_managed_test),
]
