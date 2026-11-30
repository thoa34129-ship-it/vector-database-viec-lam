"""URL patterns cho app jobs."""
from django.urls import path
from jobs import views

urlpatterns = [
    path('search/', views.job_search, name='job_search'),
    path('detail/<int:job_id>/', views.job_detail, name='job_detail'),
    path('similar/', views.similar_jobs, name='similar_jobs'),
    path('duplicates/', views.duplicate_jobs, name='duplicate_jobs'),
    path('create/', views.create_job, name='create_job'),
    path('edit/<int:job_id>/', views.edit_job, name='edit_job'),
    path('delete/<int:job_id>/', views.delete_job, name='delete_job'),
    path('my-jobs/', views.my_jobs, name='my_jobs'),
    path('save/<int:job_id>/', views.toggle_save_job, name='toggle_save_job'),
    path('saved/', views.saved_jobs, name='saved_jobs'),
    path('candidates/', views.candidate_search, name='candidate_search'),
]
