from django.urls import path, include
from rest_framework.routers import DefaultRouter
from lottery.views import (
    LotteryItemViewSet,
    CommentViewSet,
    TicketPurchaseView,
    DashboardStatsView,
    DrawScheduleView,
    HealthView
)

router = DefaultRouter()
router.register(r'lottery-items', LotteryItemViewSet, basename='lotteryitem')
router.register(r'comments', CommentViewSet, basename='comment')

urlpatterns = [
    path('', include(router.urls)),
    path('health/', HealthView.as_view(), name='health'),
    path('purchase-ticket/', TicketPurchaseView.as_view(), name='purchase-ticket'),
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard-stats'),
    path('draws/', DrawScheduleView.as_view(), name='draw-schedule'),
    
    # Admin actions
    path('admin/lottery-items/<uuid:pk>/draw/', 
         LotteryItemViewSet.as_view({'post': 'draw_winner'}), 
         name='draw-winner'),
]