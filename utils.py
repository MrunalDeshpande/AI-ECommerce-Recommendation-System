import io
import csv
from datetime import datetime
from database import get_db_connection

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False

# ==========================================================
# 1. PDF EXPORTING UTILITIES
# ==========================================================

if HAS_FPDF:
    class RecommendationPDF(FPDF):
        def header(self):
            # Design Accent - Purple Header Band
            self.set_fill_color(99, 102, 241) # Indigo/Purple Accent
            self.rect(0, 0, 210, 40, 'F')
            
            self.set_text_color(255, 255, 255)
            self.set_font('Helvetica', 'B', 20)
            self.cell(0, 10, 'E-Commerce Recommendation System', 0, 1, 'C')
            self.set_font('Helvetica', 'I', 11)
            self.cell(0, 10, 'Personalized Product Recommendation Report', 0, 1, 'C')
            self.ln(10)
            
        def footer(self):
            # Footer
            self.set_y(-15)
            self.set_text_color(150, 150, 150)
            self.set_font('Helvetica', 'I', 8)
            self.cell(0, 10, f'Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | Page {self.page_no()}', 0, 0, 'C')

    class SalesPDF(FPDF):
        def header(self):
            # Dark Blue Header Band
            self.set_fill_color(30, 41, 59) # Slate Dark Blue
            self.rect(0, 0, 210, 40, 'F')
            
            self.set_text_color(255, 255, 255)
            self.set_font('Helvetica', 'B', 22)
            self.cell(0, 10, 'E-COMMERCE ADMIN DASHBOARD', 0, 1, 'C')
            self.set_font('Helvetica', 'I', 12)
            self.cell(0, 10, 'Monthly Sales & Performance Report', 0, 1, 'C')
            self.ln(10)
            
        def footer(self):
            self.set_y(-15)
            self.set_text_color(150, 150, 150)
            self.set_font('Helvetica', 'I', 8)
            self.cell(0, 10, f'Admin Operations | Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | Page {self.page_no()}', 0, 0, 'C')

def generate_recommendation_pdf(username, recommendations):
    """
    Generates a PDF report containing top recommended products for a user.
    Returns bytes of the PDF file.
    """
    if not HAS_FPDF:
        # Fallback to Text stream if FPDF is missing
        output = io.StringIO()
        output.write(f"E-COMMERCE RECOMMENDATION SYSTEM REPORT\n")
        output.write(f"User: {username}\n")
        output.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        output.write("=" * 60 + "\n\n")
        for i, rec in enumerate(recommendations, 1):
            output.write(f"{i}. {rec['name']} (${rec['price']})\n")
            output.write(f"   Category: {rec['category']} | Brand: {rec['brand']} | Rating: {rec['rating']}/5\n")
            output.write(f"   Description: {rec['description']}\n\n")
        return output.getvalue().encode('utf-8')

    pdf = RecommendationPDF()
    pdf.add_page()
    pdf.set_y(45)
    pdf.set_font('Helvetica', 'B', 14)
    pdf.set_text_color(50, 50, 50)
    pdf.cell(0, 10, f"Hello, {username}! Here are your tailored suggestions:", 0, 1, 'L')
    pdf.ln(5)

    for i, rec in enumerate(recommendations, 1):
        # Product Card Box in PDF
        pdf.set_fill_color(248, 250, 252) # Light blue-gray background
        pdf.rect(10, pdf.get_y(), 190, 32, 'F')
        
        pdf.set_x(12)
        pdf.set_font('Helvetica', 'B', 11)
        pdf.set_text_color(79, 70, 229) # Purple highlight for name
        pdf.cell(150, 8, f"{i}. {rec['name']}", 0, 0, 'L')
        
        pdf.set_font('Helvetica', 'B', 11)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(38, 8, f"${rec['price']:.2f}", 0, 1, 'R')
        
        # Meta info
        pdf.set_x(12)
        pdf.set_font('Helvetica', 'B', 9)
        pdf.set_text_color(100, 100, 100)
        meta_text = f"Category: {rec['category']}  |  Brand: {rec['brand']}  |  Rating: {rec['rating']}/5.0"
        if rec['discount'] > 0:
            meta_text += f"  |  Discount: {rec['discount']}% OFF"
        pdf.cell(0, 6, meta_text, 0, 1, 'L')
        
        # Description
        pdf.set_x(12)
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(50, 50, 50)
        desc = rec['description']
        if len(desc) > 110:
            desc = desc[:107] + "..."
        pdf.cell(0, 6, desc, 0, 1, 'L')
        pdf.ln(8)
        
    return pdf.output()

def generate_sales_pdf(stats, recent_orders):
    """
    Generates a PDF sales report for admin review.
    """
    if not HAS_FPDF:
        # Fallback to Text stream if FPDF is missing
        output = io.StringIO()
        output.write("E-COMMERCE SYSTEM SALES REPORT\n")
        output.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        output.write(f"Total Revenue: ${stats['total_revenue']:.2f}\n")
        output.write(f"Total Orders: {stats['total_orders']}\n")
        output.write(f"Total Users: {stats['total_users']}\n")
        output.write(f"Total Products: {stats['total_products']}\n\n")
        output.write("RECENT ORDERS:\n")
        for order in recent_orders:
            output.write(f"Order #{order['id']} - User ID: {order['user_id']} - Total: ${order['total_price']:.2f} - Status: {order['status']}\n")
        return output.getvalue().encode('utf-8')

    pdf = SalesPDF()
    pdf.add_page()
    pdf.set_y(45)
    
    # Grid summary boxes
    pdf.set_font('Helvetica', 'B', 14)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 10, 'Business Summary Metrics', 0, 1, 'L')
    pdf.ln(2)
    
    # 4 columns for summary cards
    card_w = 45
    
    # Revenue Card
    pdf.set_fill_color(239, 246, 255) # Light blue
    pdf.rect(10, pdf.get_y(), card_w, 20, 'F')
    pdf.set_xy(10, pdf.get_y() + 2)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(59, 130, 246)
    pdf.cell(card_w, 4, 'TOTAL REVENUE', 0, 1, 'C')
    pdf.set_font('Helvetica', 'B', 12)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(card_w, 8, f"${stats['total_revenue']:.2f}", 0, 1, 'C')
    
    # Orders Card
    pdf.set_fill_color(240, 253, 244) # Light green
    pdf.rect(58, pdf.get_y() - 14, card_w, 20, 'F')
    pdf.set_xy(58, pdf.get_y() - 12)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(34, 197, 94)
    pdf.cell(card_w, 4, 'TOTAL ORDERS', 0, 1, 'C')
    pdf.set_font('Helvetica', 'B', 12)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(card_w, 8, str(stats['total_orders']), 0, 1, 'C')
    
    # Users Card
    pdf.set_fill_color(254, 243, 199) # Light amber
    pdf.rect(106, pdf.get_y() - 14, card_w, 20, 'F')
    pdf.set_xy(106, pdf.get_y() - 12)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(217, 119, 6)
    pdf.cell(card_w, 4, 'TOTAL USERS', 0, 1, 'C')
    pdf.set_font('Helvetica', 'B', 12)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(card_w, 8, str(stats['total_users']), 0, 1, 'C')
    
    # Products Card
    pdf.set_fill_color(250, 245, 255) # Light purple
    pdf.rect(154, pdf.get_y() - 14, card_w, 20, 'F')
    pdf.set_xy(154, pdf.get_y() - 12)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(147, 51, 234)
    pdf.cell(card_w, 4, 'TOTAL PRODUCTS', 0, 1, 'C')
    pdf.set_font('Helvetica', 'B', 12)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(card_w, 8, str(stats['total_products']), 0, 1, 'C')
    
    pdf.ln(12)
    pdf.set_x(10)
    pdf.set_font('Helvetica', 'B', 14)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 10, 'Recent Customer Orders', 0, 1, 'L')
    pdf.ln(2)
    
    # Table headers
    pdf.set_fill_color(71, 85, 105) # Slate header
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Helvetica', 'B', 10)
    
    pdf.cell(30, 8, 'Order ID', 1, 0, 'C', True)
    pdf.cell(50, 8, 'User ID / Email', 1, 0, 'L', True)
    pdf.cell(40, 8, 'Total Cost', 1, 0, 'C', True)
    pdf.cell(35, 8, 'Status', 1, 0, 'C', True)
    pdf.cell(35, 8, 'Date Placed', 1, 1, 'C', True)
    
    # Table rows
    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(50, 50, 50)
    for i, order in enumerate(recent_orders):
        # Zebra striping
        fill = (i % 2 == 1)
        pdf.set_fill_color(248, 250, 252) if fill else pdf.set_fill_color(255, 255, 255)
        
        pdf.cell(30, 7, f"Order #{order['id']}", 1, 0, 'C', fill)
        pdf.cell(50, 7, f"User {order['user_id']} ({order['username']})", 1, 0, 'L', fill)
        pdf.cell(40, 7, f"${order['total_price']:.2f}", 1, 0, 'C', fill)
        pdf.cell(35, 7, order['status'], 1, 0, 'C', fill)
        pdf.cell(35, 7, order['created_at'][:10] if order['created_at'] else '-', 1, 1, 'C', fill)
        
    return pdf.output()

# ==========================================================
# 2. CSV EXPORT UTILITY
# ==========================================================

def generate_user_activity_csv():
    """
    Gathers user activity metrics (browsing history and ratings count)
    and formats them as a CSV file to download.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['User ID', 'Username', 'Email', 'Total Ratings Given', 'Avg Rating Value', 'Browsing Views Count', 'Total Items Purchased'])
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Gather aggregate statistics for each user
    query = """
        SELECT 
            u.id, 
            u.username, 
            u.email,
            (SELECT COUNT(*) FROM ratings r WHERE r.user_id = u.id) as total_ratings,
            (SELECT AVG(rating) FROM ratings r WHERE r.user_id = u.id) as avg_rating,
            (SELECT COUNT(*) FROM browsing_history h WHERE h.user_id = u.id) as total_history,
            (SELECT SUM(oi.quantity) FROM orders o JOIN order_items oi ON o.id = oi.order_id WHERE o.user_id = u.id) as total_purchased
        FROM users u
        WHERE u.role != 'admin'
        ORDER BY u.id ASC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    
    for row in rows:
        avg_rating = round(row['avg_rating'], 2) if row['avg_rating'] else 0.0
        tot_purchased = row['total_purchased'] if row['total_purchased'] else 0
        writer.writerow([
            row['id'],
            row['username'],
            row['email'],
            row['total_ratings'],
            avg_rating,
            row['total_history'],
            tot_purchased
        ])
        
    return output.getvalue().encode('utf-8')
