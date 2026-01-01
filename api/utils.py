import uuid
import random
import string
from datetime import datetime

def generate_ticket_number(lottery_item):
    """Generate unique ticket number"""
    prefix = lottery_item.item_type[:3].upper()
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.digits, k=6))
    
    return f"{prefix}-{timestamp}-{random_str}"


def process_payment(amount, payment_token=None, customer_email=None):
    """
    Mock payment processing function.
    In production, integrate with Stripe, PayPal, etc.
    """
    # This is a mock implementation
    # Replace with actual payment gateway integration
    
    if not payment_token:
        # For demo purposes, allow without token
        return {
            'success': True,
            'transaction_id': f"txn_{uuid.uuid4().hex[:16]}",
            'message': 'Payment processed successfully'
        }
    
    # Actual payment processing would go here
    # stripe.Charge.create(...)
    
    return {
        'success': True,
        'transaction_id': f"txn_{uuid.uuid4().hex[:16]}",
        'message': 'Payment processed successfully'
    }


def send_ticket_email(tickets):
    """
    Send ticket confirmation email
    Should be called asynchronously (Celery task)
    """
    # Implement email sending logic
    pass