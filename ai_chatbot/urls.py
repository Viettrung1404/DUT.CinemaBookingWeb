from django.urls import path

from . import views

app_name = 'ai_chatbot'

urlpatterns = [
    path('chatbot/', views.chat_page, name='chat_page'),
    path('ai-chatbot/', views.chat_page, name='chat_page_alias'),
    path('chat', views.chat_api, name='chat_api'),
    path('chat/stream', views.chat_stream_api, name='chat_stream_api'),
    path('chat/reset', views.reset_chat_memory, name='reset_chat_memory'),
]
