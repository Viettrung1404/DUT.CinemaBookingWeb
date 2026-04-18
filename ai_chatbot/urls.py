from django.urls import path
from . import views

app_name = 'ai_chatbot'

urlpatterns = [
    path('api/chat/', views.ChatAPIView.as_view(), name='chat_api'),
    path('api/history/', views.ChatHistoryView.as_view(), name='chat_history'),
]
