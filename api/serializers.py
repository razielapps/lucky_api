from rest_framework import serializers
from .models import LotteryItem, Ticket, Comment, DrawResult
from django.core.validators import MinValueValidator


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(max_length=255)
    author_email = serializers.EmailField(required=False)
    
    class Meta:
        model = Comment
        fields = [
            'id', 'lottery_item', 'author_name', 'author_email', 
            'content', 'rating', 'is_approved', 'is_featured',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['is_approved', 'is_featured', 'created_at', 'updated_at']


class LotteryItemSerializer(serializers.ModelSerializer):
    comments = CommentSerializer(many=True, read_only=True)
    tickets_remaining = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.FloatField(read_only=True)
    is_sold_out = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = LotteryItem
        fields = [
            'id', 'title', 'description', 'original_price', 'ticket_price',
            'max_tickets', 'tickets_sold', 'status', 'item_type', 'brand',
            'model', 'year', 'color', 'location', 'cash_value', 'main_image',
            'gallery_images', 'created_at', 'updated_at', 'draw_date',
            'comments', 'tickets_remaining', 'progress_percentage', 'is_sold_out'
        ]
        read_only_fields = ['tickets_sold', 'status', 'created_at', 'updated_at']


class AdminLotteryItemSerializer(LotteryItemSerializer):
    """Extended serializer for admin with all fields"""
    
    class Meta(LotteryItemSerializer.Meta):
        read_only_fields = ['tickets_sold', 'created_at', 'updated_at']


class TicketSerializer(serializers.ModelSerializer):
    lottery_item_title = serializers.CharField(source='lottery_item.title', read_only=True)
    
    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_number', 'lottery_item', 'lottery_item_title',
            'customer_email', 'customer_name', 'customer_phone',
            'transaction_id', 'amount_paid', 'currency',
            'is_active', 'purchased_at'
        ]
        read_only_fields = fields


class TicketPurchaseSerializer(serializers.Serializer):
    lottery_item_id = serializers.UUIDField()
    customer_email = serializers.EmailField()
    customer_name = serializers.CharField(max_length=255)
    customer_phone = serializers.CharField(max_length=20, required=False)
    quantity = serializers.IntegerField(
        min_value=1, 
        max_value=100,
        default=1
    )
    payment_token = serializers.CharField(required=False)  # For Stripe/PCI compliance
    currency = serializers.CharField(max_length=3, default='USD')
    
    def validate_quantity(self, value):
        if value > 100:
            raise serializers.ValidationError("Maximum 100 tickets per purchase")
        return value


class DrawResultSerializer(serializers.ModelSerializer):
    lottery_item_title = serializers.CharField(source='lottery_item.title', read_only=True)
    winner_email = serializers.CharField(source='winning_ticket.customer_email', read_only=True)
    winner_name = serializers.CharField(source='winning_ticket.customer_name', read_only=True)
    winning_ticket_number = serializers.CharField(source='winning_ticket.ticket_number', read_only=True)
    
    class Meta:
        model = DrawResult
        fields = [
            'id', 'lottery_item', 'lottery_item_title', 'winning_ticket',
            'winning_ticket_number', 'winner_email', 'winner_name',
            'total_tickets', 'total_revenue', 'draw_method',
            'draw_conducted_by', 'drawn_at'
        ]