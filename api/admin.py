from django.contrib import admin
from django.utils.html import format_html
from .models import LotteryItem, Ticket, Comment, DrawResult

@admin.register(LotteryItem)
class LotteryItemAdmin(admin.ModelAdmin):
    list_display = ['title', 'item_type', 'ticket_price', 'max_tickets', 
                   'tickets_sold', 'status', 'progress_bar', 'draw_date']
    list_filter = ['status', 'item_type', 'created_at']
    search_fields = ['title', 'description', 'brand', 'model']
    readonly_fields = ['tickets_sold', 'created_at', 'updated_at']
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'item_type', 'status')
        }),
        ('Pricing & Tickets', {
            'fields': ('original_price', 'ticket_price', 'max_tickets', 'tickets_sold')
        }),
        ('Item Details', {
            'fields': ('brand', 'model', 'year', 'color', 'location', 'cash_value')
        }),
        ('Media', {
            'fields': ('main_image', 'gallery_images')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'draw_date', 'announced_at')
        }),
        ('Winner', {
            'fields': ('winning_ticket',)
        }),
    )
    
    def progress_bar(self, obj):
        percentage = obj.progress_percentage
        color = 'green' if percentage >= 80 else 'orange' if percentage >= 50 else 'red'
        return format_html(
            '<div style="background: lightgray; width: 100px; height: 20px;">'
            '<div style="background: {}; width: {}%; height: 100%;"></div>'
            '</div> {}%',
            color, percentage, round(percentage, 1)
        )
    progress_bar.short_description = 'Progress'
    
    actions = ['draw_winner_action']
    
    def draw_winner_action(self, request, queryset):
        from .utils import draw_winner  # You'll need to implement this
        for item in queryset:
            if item.status == 'sold_out' and not item.winning_ticket:
                draw_winner(item)
        self.message_user(request, "Draw process initiated for selected items.")
    draw_winner_action.short_description = "Draw winner for selected lotteries"


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['ticket_number', 'lottery_item', 'customer_email', 
                   'customer_name', 'amount_paid', 'purchased_at']
    list_filter = ['lottery_item', 'purchased_at']
    search_fields = ['ticket_number', 'customer_email', 'customer_name']
    readonly_fields = ['purchased_at']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['author_name', 'lottery_item', 'rating', 'is_approved', 
                   'is_featured', 'created_at']
    list_filter = ['is_approved', 'is_featured', 'rating', 'created_at']
    search_fields = ['author_name', 'content', 'lottery_item__title']
    actions = ['approve_comments', 'feature_comments']
    
    def approve_comments(self, request, queryset):
        queryset.update(is_approved=True)
        self.message_user(request, "Selected comments have been approved.")
    approve_comments.short_description = "Approve selected comments"
    
    def feature_comments(self, request, queryset):
        queryset.update(is_featured=True)
        self.message_user(request, "Selected comments have been featured.")
    feature_comments.short_description = "Feature selected comments"


@admin.register(DrawResult)
class DrawResultAdmin(admin.ModelAdmin):
    list_display = ['lottery_item', 'winner_email', 'winner_name', 
                   'total_tickets', 'total_revenue', 'drawn_at']
    readonly_fields = ['drawn_at']