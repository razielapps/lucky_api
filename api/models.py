from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
import uuid

class LotteryItem(models.Model):
    LOTTERY_STATUS = (
        ('active', 'Active'),
        ('sold_out', 'Sold Out'),
        ('draw_pending', 'Draw Pending'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField()
    original_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    ticket_price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    max_tickets = models.PositiveIntegerField()
    tickets_sold = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=LOTTERY_STATUS, default='active')
    
    # Item details (could be normalized, but keeping simple for demo)
    item_type = models.CharField(max_length=50)  # car, house, cash, etc.
    brand = models.CharField(max_length=100, blank=True, null=True)
    model = models.CharField(max_length=100, blank=True, null=True)
    year = models.IntegerField(blank=True, null=True)
    color = models.CharField(max_length=50, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    cash_value = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    
    # Images/Media (store S3/Cloudinary URLs)
    main_image = models.URLField(max_length=500, blank=True, null=True)
    gallery_images = models.JSONField(default=list, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    draw_date = models.DateTimeField(blank=True, null=True)
    announced_at = models.DateTimeField(blank=True, null=True)
    
    # Winner info (populated after draw)
    winning_ticket = models.OneToOneField(
        'Ticket', 
        on_delete=models.SET_NULL, 
        related_name='won_item',
        blank=True, 
        null=True
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'draw_date']),
            models.Index(fields=['item_type']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"
    
    @property
    def is_sold_out(self):
        return self.tickets_sold >= self.max_tickets
    
    @property
    def tickets_remaining(self):
        return self.max_tickets - self.tickets_sold
    
    @property
    def progress_percentage(self):
        if self.max_tickets == 0:
            return 0
        return (self.tickets_sold / self.max_tickets) * 100
    
    def save(self, *args, **kwargs):
        # Auto-update status based on tickets
        if self.tickets_sold >= self.max_tickets and self.status == 'active':
            self.status = 'sold_out'
            if not self.draw_date:
                self.draw_date = timezone.now()
        
        super().save(*args, **kwargs)


class Ticket(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lottery_item = models.ForeignKey(LotteryItem, on_delete=models.CASCADE, related_name='tickets')
    ticket_number = models.CharField(max_length=50, unique=True)
    
    # User info (could be extended with User model if auth added later)
    customer_email = models.EmailField()
    customer_name = models.CharField(max_length=255)
    customer_phone = models.CharField(max_length=20, blank=True, null=True)
    
    # Payment info
    transaction_id = models.CharField(max_length=100, unique=True)
    amount_paid = models.DecimalField(max_digits=8, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    
    # Status
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    purchased_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-purchased_at']
        indexes = [
            models.Index(fields=['ticket_number']),
            models.Index(fields=['customer_email']),
            models.Index(fields=['lottery_item', 'purchased_at']),
        ]
    
    def __str__(self):
        return f"{self.ticket_number} - {self.customer_email}"


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    lottery_item = models.ForeignKey(LotteryItem, on_delete=models.CASCADE, related_name='comments')
    
    # Commenter info
    author_name = models.CharField(max_length=255)
    author_email = models.EmailField(blank=True, null=True)
    
    # Content
    content = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)  # 1-5 stars
    
    # Moderation
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Comment by {self.author_name} on {self.lottery_item.title}"


class DrawResult(models.Model):
    lottery_item = models.OneToOneField(LotteryItem, on_delete=models.CASCADE, related_name='draw_result')
    winning_ticket = models.OneToOneField(Ticket, on_delete=models.CASCADE, related_name='winning_draw')
    
    # Draw details
    total_tickets = models.PositiveIntegerField()
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Draw process info
    draw_method = models.CharField(max_length=50, default='random_selection')
    draw_conducted_by = models.CharField(max_length=255, blank=True, null=True)
    
    # Timestamps
    drawn_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-drawn_at']
    
    def __str__(self):
        return f"Draw for {self.lottery_item.title} - Winner: {self.winning_ticket.customer_email}"