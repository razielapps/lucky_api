from rest_framework import viewsets, status, generics, mixins
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, JSONParser
from django.db import transaction
from django.db.models import Q, Count, Sum
from django.utils import timezone
from django.core.cache import cache
import random

from .models import LotteryItem, Ticket, Comment, DrawResult
from .serializers import (
    LotteryItemSerializer, 
    TicketPurchaseSerializer, 
    CommentSerializer,
    AdminLotteryItemSerializer,
    DrawResultSerializer,
    TicketSerializer
)
from .permissions import IsAdminOrReadOnly
from .utils import generate_ticket_number, process_payment, send_ticket_email


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "status": "ok",
            "timestamp": timezone.now().isoformat(),
            "service": "lottery-api"
        })


class LotteryItemViewSet(viewsets.ModelViewSet):
    """
    ViewSet for lottery items with public read access and admin write access
    """
    permission_classes = [IsAdminOrReadOnly]
    parser_classes = [MultiPartParser, JSONParser]
    
    def get_queryset(self):
        queryset = LotteryItem.objects.all()
        
        # Filtering options
        status = self.request.query_params.get('status', None)
        item_type = self.request.query_params.get('type', None)
        min_price = self.request.query_params.get('min_price', None)
        max_price = self.request.query_params.get('max_price', None)
        
        if status:
            queryset = queryset.filter(status=status)
        if item_type:
            queryset = queryset.filter(item_type=item_type)
        if min_price:
            queryset = queryset.filter(ticket_price__gte=min_price)
        if max_price:
            queryset = queryset.filter(ticket_price__lte=max_price)
        
        # Only show active items to non-admin users
        if not self.request.user.is_staff:
            queryset = queryset.filter(status='active')
        
        return queryset.select_related('winning_ticket').prefetch_related('comments')
    
    def get_serializer_class(self):
        if self.request.user.is_staff:
            return AdminLotteryItemSerializer
        return LotteryItemSerializer
    
    @action(detail=True, methods=['get'])
    def tickets(self, request, pk=None):
        """Get all tickets for a specific lottery item (admin only)"""
        if not request.user.is_staff:
            return Response(
                {"detail": "Not authorized."}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        lottery_item = self.get_object()
        tickets = lottery_item.tickets.all()
        serializer = TicketSerializer(tickets, many=True)
        
        return Response({
            'lottery_item': lottery_item.title,
            'total_tickets': tickets.count(),
            'tickets': serializer.data
        })
    
    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def draw_winner(self, request, pk=None):
        """Admin endpoint to draw a winner for sold-out lottery"""
        lottery_item = self.get_object()
        
        if lottery_item.status != 'sold_out':
            return Response(
                {"detail": "Lottery is not sold out yet."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if lottery_item.winning_ticket:
            return Response(
                {"detail": "Winner has already been drawn."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get all active tickets
        tickets = lottery_item.tickets.filter(is_active=True)
        if not tickets.exists():
            return Response(
                {"detail": "No valid tickets found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Random selection
        winning_ticket = random.choice(list(tickets))
        
        with transaction.atomic():
            # Update lottery item
            lottery_item.winning_ticket = winning_ticket
            lottery_item.status = 'completed'
            lottery_item.announced_at = timezone.now()
            lottery_item.save()
            
            # Create draw result record
            draw_result = DrawResult.objects.create(
                lottery_item=lottery_item,
                winning_ticket=winning_ticket,
                total_tickets=tickets.count(),
                total_revenue=tickets.aggregate(total=Sum('amount_paid'))['total'] or 0,
                draw_conducted_by=request.user.email if request.user.is_authenticated else 'System'
            )
        
        # Send notification to winner (implement in background task)
        # send_winner_notification.delay(winning_ticket.id)
        
        serializer = DrawResultSerializer(draw_result)
        return Response({
            'message': 'Winner drawn successfully!',
            'draw_result': serializer.data
        })
    
    @action(detail=False, methods=['get'])
    def featured(self, request):
        """Get featured lottery items"""
        queryset = self.get_queryset().filter(
            status='active'
        ).order_by('?')[:6]  # Random 6 items
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def stats(self, request, pk=None):
        """Get statistics for a lottery item"""
        lottery_item = self.get_object()
        
        return Response({
            'tickets_sold': lottery_item.tickets_sold,
            'tickets_remaining': lottery_item.tickets_remaining,
            'progress_percentage': lottery_item.progress_percentage,
            'total_revenue': lottery_item.tickets.aggregate(
                total=Sum('amount_paid')
            )['total'] or 0,
            'is_sold_out': lottery_item.is_sold_out,
            'draw_date': lottery_item.draw_date,
        })


class TicketPurchaseView(APIView):
    """
    Endpoint for purchasing lottery tickets
    """
    permission_classes = [AllowAny]
    
    @transaction.atomic
    def post(self, request):
        serializer = TicketPurchaseSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        # Get lottery item
        try:
            lottery_item = LotteryItem.objects.get(id=data['lottery_item_id'], status='active')
        except LotteryItem.DoesNotExist:
            return Response(
                {"detail": "Lottery item not found or not active."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check ticket availability
        if lottery_item.tickets_sold >= lottery_item.max_tickets:
            return Response(
                {"detail": "All tickets for this lottery have been sold."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Process payment (integrate with Stripe/PayPal)
        # This is a placeholder - implement actual payment processing
        payment_result = process_payment(
            amount=lottery_item.ticket_price * data['quantity'],
            payment_token=data.get('payment_token'),
            customer_email=data['customer_email']
        )
        
        if not payment_result['success']:
            return Response(
                {"detail": payment_result['message']},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create tickets
        tickets = []
        for i in range(data['quantity']):
            # Check if we still have tickets available
            if lottery_item.tickets_sold + i >= lottery_item.max_tickets:
                break
            
            ticket = Ticket.objects.create(
                lottery_item=lottery_item,
                ticket_number=generate_ticket_number(lottery_item),
                customer_email=data['customer_email'],
                customer_name=data['customer_name'],
                customer_phone=data.get('customer_phone'),
                transaction_id=payment_result['transaction_id'],
                amount_paid=lottery_item.ticket_price,
                currency=data.get('currency', 'USD')
            )
            tickets.append(ticket)
        
        # Update lottery item ticket count
        tickets_created = len(tickets)
        lottery_item.tickets_sold += tickets_created
        lottery_item.save()
        
        # Send email confirmation (use Celery for background task)
        # send_ticket_email.delay([t.id for t in tickets])
        
        return Response({
            'message': f'Successfully purchased {tickets_created} ticket(s)',
            'transaction_id': payment_result['transaction_id'],
            'tickets': TicketSerializer(tickets, many=True).data,
            'lottery_item': lottery_item.title,
            'tickets_remaining': lottery_item.tickets_remaining
        })


class CommentViewSet(viewsets.ModelViewSet):
    """
    ViewSet for comments on lottery items
    """
    permission_classes = [AllowAny]
    serializer_class = CommentSerializer
    
    def get_queryset(self):
        # Only show approved comments to public
        queryset = Comment.objects.filter(is_approved=True)
        
        lottery_item_id = self.request.query_params.get('lottery_item', None)
        if lottery_item_id:
            queryset = queryset.filter(lottery_item_id=lottery_item_id)
        
        return queryset.select_related('lottery_item')
    
    def perform_create(self, serializer):
        # Auto-approve if from admin
        if self.request.user.is_staff:
            serializer.save(is_approved=True)
        else:
            serializer.save(is_approved=False)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def pending(self, request):
        """Admin endpoint to get pending comments for moderation"""
        pending_comments = Comment.objects.filter(is_approved=False)
        serializer = self.get_serializer(pending_comments, many=True)
        return Response(serializer.data)


class DashboardStatsView(APIView):
    """
    Admin dashboard statistics
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # Cache statistics for 5 minutes
        cache_key = 'dashboard_stats'
        stats = cache.get(cache_key)
        
        if not stats:
            total_items = LotteryItem.objects.count()
            active_items = LotteryItem.objects.filter(status='active').count()
            sold_out_items = LotteryItem.objects.filter(status='sold_out').count()
            completed_items = LotteryItem.objects.filter(status='completed').count()
            
            total_tickets = Ticket.objects.count()
            total_revenue = Ticket.objects.aggregate(total=Sum('amount_paid'))['total'] or 0
            
            recent_tickets = Ticket.objects.select_related('lottery_item').order_by('-purchased_at')[:10]
            
            stats = {
                'overview': {
                    'total_lottery_items': total_items,
                    'active_lotteries': active_items,
                    'sold_out_lotteries': sold_out_items,
                    'completed_lotteries': completed_items,
                    'total_tickets_sold': total_tickets,
                    'total_revenue': float(total_revenue),
                },
                'recent_activity': {
                    'recent_tickets': TicketSerializer(recent_tickets, many=True).data,
                }
            }
            
            cache.set(cache_key, stats, 300)  # 5 minutes cache
        
        return Response(stats)


class DrawScheduleView(APIView):
    """
    View for upcoming and past draws
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        upcoming = LotteryItem.objects.filter(
            status='sold_out',
            winning_ticket__isnull=True
        ).order_by('draw_date')
        
        past_draws = DrawResult.objects.select_related(
            'lottery_item', 'winning_ticket'
        ).order_by('-drawn_at')[:50]
        
        return Response({
            'upcoming_draws': LotteryItemSerializer(upcoming, many=True).data,
            'past_draws': DrawResultSerializer(past_draws, many=True).data
        })