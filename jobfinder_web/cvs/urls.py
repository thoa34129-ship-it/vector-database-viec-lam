"""URL patterns cho app cvs."""
from django.urls import path
from cvs import views

urlpatterns = [
    path('upload/', views.upload_cv, name='upload_cv'),
    path('review/<int:cv_id>/', views.review_cv, name='review_cv'),
    path('my-cvs/', views.my_cvs, name='my_cvs'),
    path('delete/<int:cv_id>/', views.delete_cv, name='delete_cv'),
    path('toggle/<int:cv_id>/', views.toggle_cv_visibility, name='toggle_cv_visibility'),
    path('recommend/', views.cv_recommendations, name='cv_recommendations'),
]
