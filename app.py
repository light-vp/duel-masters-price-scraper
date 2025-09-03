from flask import Flask, render_template
from flask_socketio import SocketIO
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import random
import statistics
import re
from difflib import SequenceMatcher
from collections import defaultdict

# --- FLASK APP INITIALIZATION ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key!'
socketio = SocketIO(app)

# --- CONFIGURATION ---
INPUT_CSV = 'cards.csv'
EBAY_DOMAIN = 'https://www.ebay.co.uk'
CURRENCY_SYMBOL = '£'

# Enhanced filtering configuration
BULK_KEYWORDS = ['lot', 'collection', 'bundle', 'set', 'joblot', 'x10', 'x20', 'x50', 'bulk', 'wholesale']
EXCLUDE_KEYWORDS = ['damaged', 'poor', 'heavily played', 'hp', 'fake', 'proxy', 'custom', 'print', 'reprint']
CONDITION_KEYWORDS = {
    'mint': 1.0,
    'near mint': 0.95,
    'nm': 0.95,
    'excellent': 0.9,
    'very good': 0.8,
    'good': 0.7,
    'light play': 0.85,
    'lp': 0.85,
    'played': 0.6,
    'moderate play': 0.6,
    'mp': 0.6
}

# Minimum similarity threshold for card name matching
SIMILARITY_THRESHOLD = 0.7
# Maximum number of listings to consider for averaging
MAX_LISTINGS = 5

# --- ENHANCED SCRAPER FUNCTIONS ---

def normalize_card_name(name):
    """Normalize card name for better matching."""
    normalized = re.sub(r'[^\w\s]', '', name.lower())
    normalized = ' '.join(normalized.split())
    return normalized

def calculate_similarity(card_name, listing_title):
    """Calculate similarity between card name and listing title with debugging."""
    norm_card = normalize_card_name(card_name)
    norm_title = normalize_card_name(listing_title)
    similarity = SequenceMatcher(None, norm_card, norm_title).ratio()
    
    if similarity < SIMILARITY_THRESHOLD:
        print(f"      🔍 Similarity check:")
        print(f"        Card: '{norm_card}'")
        print(f"        Title: '{norm_title}'")
        print(f"        Score: {similarity:.3f} (threshold: {SIMILARITY_THRESHOLD})")
    
    return similarity

def extract_condition_modifier(title):
    """Extract condition from title and return price modifier."""
    title_lower = title.lower()
    for condition, modifier in CONDITION_KEYWORDS.items():
        if condition in title_lower:
            return modifier, condition
    return 1.0, 'unknown'

def is_valid_listing(card_name, title, price_text):
    """Enhanced validation for listings with detailed logging."""
    title_lower = title.lower()
    
    # Exclude listings with a price range
    if ' to ' in price_text.lower():
        return False, "price range listing"
    
    bulk_found = [keyword for keyword in BULK_KEYWORDS if keyword in title_lower]
    if bulk_found:
        return False, f"bulk listing (found: {', '.join(bulk_found)})"
    
    exclude_found = [keyword for keyword in EXCLUDE_KEYWORDS if keyword in title_lower]
    if exclude_found:
        return False, f"damaged/fake item (found: {', '.join(exclude_found)})"
    
    price_match = re.search(r'£?([\d,]+\.?\d*)', price_text)
    if not price_match:
        return False, f"no valid price (text: '{price_text}')"
    
    try:
        price_value = float(price_match.group(1).replace(',', ''))
    except ValueError:
        return False, f"invalid price format (matched: '{price_match.group(1)}')"
    
    if price_value < 0.10:
        return False, f"price too low (£{price_value})"
    if price_value > 1000:
        return False, f"price too high (£{price_value})"
    
    similarity = calculate_similarity(card_name, title)
    if similarity < SIMILARITY_THRESHOLD:
        return False, f"low similarity ({similarity:.3f} < {SIMILARITY_THRESHOLD})"
    
    return True, f"valid (similarity: {similarity:.3f}, price: £{price_value})"

def get_ebay_average_price(card_name):
    """
    Scrapes eBay for prices using the updated selectors and human-like behavior.
    """
    print(f"\n🔍 SCRAPING: '{card_name}'")
    
    #Create + between all words in the card name
    search_query = '+'.join(card_name.split())
    search_query += "+Duel+Masters+Card"
    search_url = f"{EBAY_DOMAIN}/sch/i.html?_nkw={search_query}"
    print(f"🌐 URL: {search_url}")

    # --- Set up session with human-like headers ---
    session = requests.Session()
    
    # More comprehensive and rotating headers
    user_agents = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15'
    ]
    
    headers = {
        'User-Agent': random.choice(user_agents),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-GB,en-US;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Cache-Control': 'max-age=0',
        'Referer': 'https://www.ebay.co.uk/',
    }

    try:
        # Add random delay before request (simulate user thinking time)
        initial_delay = random.uniform(3, 8)  # Increased delay to appear more human
        time.sleep(initial_delay)
        
        response = session.get(search_url, headers=headers, timeout=15)
        response.raise_for_status()
        
        print(f"✅ Successfully fetched page (Status: {response.status_code})")
        
        # Check if we got a challenge page instead of search results
        if "Pardon our interruption" in response.text or "Checking your browser" in response.text:
            print("⚠️  WARNING: Received eBay challenge/bot protection page")
            print("   This means eBay is blocking automated requests")
            print("   Try using a VPN, different IP, or reduce request frequency")
            print("   Consider implementing these solutions:")
            print("   1. Use Selenium with a real browser")
            print("   2. Implement proxies/rotation")
            print("   3. Add cookies from a real browser session")
            print("   4. Use eBay's official API instead")
            return 0.0, "eBay bot protection activated - try different approach", search_url
        
        soup = BeautifulSoup(response.text, 'html.parser')
        with open("extracted.html", "w", encoding='utf-8') as f:
            f.write(str(soup))
            print("Successfully completed file write.")


        # --- UPDATED: Use the correct selector based on current eBay structure ---
        listings = soup.select('li.s-item')
        
        if not listings:
            print("❌ No listings found with selector 'li.s-item'")
            # Try alternative selector
            listings = soup.select('ul.srp-results li')
            if not listings:
                print("❌ No listings found with alternative selector either")
                return 0.0, "No listings found", search_url

        print(f"✅ Found {len(listings)} potential listings. Checking the first {MAX_LISTINGS}.")

        valid_prices = []
        
        for i, listing in enumerate(listings[:MAX_LISTINGS]):
            # Add small delay between processing items (simulate reading time)
            if i > 0:
                item_delay = random.uniform(0.2, 0.8)  # Shorter delay for production
                time.sleep(item_delay)
            
            # --- UPDATED: Extract title and price using current eBay structure ---
            title_elem = listing.select_one('.s-item__title')
            title = title_elem.get_text(strip=True) if title_elem else 'No Title'
            
            # Extract price from s-item__price span
            price_elem = listing.select_one('.s-item__price')
            price_text = price_elem.get_text(strip=True) if price_elem else 'No Price'
            
            print(f"📋 Item {i+1}: {title[:50]}... | {price_text}")
            
            is_valid, reason = is_valid_listing(card_name, title, price_text)
            
            if is_valid:
                # The validation already confirms a valid, non-range price
                price_match = re.search(r'£?([\d,]+\.?\d*)', price_text)
                if price_match:
                    try:
                        price = float(price_match.group(1).replace(',', ''))
                        valid_prices.append(price)
                        print(f"  ✅ Valid price found: £{price:.2f}")
                    except ValueError:
                        print(f"  ❌ Invalid price format detected: {price_text}")
            else:
                print(f"  ❌ Skipped: {reason}")
                
            # Occasionally add longer pauses (simulate user getting distracted)
            if random.random() < 0.05:  # 5% chance, reduced for production
                longer_pause = random.uniform(2, 4)
                print(f"Taking a longer pause ({longer_pause:.1f}s)...")
                time.sleep(longer_pause)
        
        session.close()
        
        if not valid_prices:
            return 0.0, f"No valid prices found from the first {len(listings[:MAX_LISTINGS])} listings", search_url
            
        avg_price = sum(valid_prices) / len(valid_prices)
        note = f"Average of {len(valid_prices)} valid prices: £{min(valid_prices):.2f} - £{max(valid_prices):.2f}"
        
        print(f"💰 RESULT: £{avg_price:.2f} from {len(valid_prices)} prices")
        return round(avg_price, 2), note, search_url
        
    except Exception as e:
        if 'session' in locals():
            session.close()
        error_note = f"Error during scraping: {str(e)[:100]}"
        print(f"❌ ERROR: {error_note}")
        return 0.0, error_note, search_url

# --- FLASK ROUTES AND WEBSOCKETS ---

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('start_scraping')
def handle_start_scraping(data):
    print("\n" + "="*80)
    print("🚀 ENHANCED SCRAPING PROCESS STARTED")
    print("="*80)
    
    try:
        df = pd.read_csv(INPUT_CSV)
        total_cards = len(df)
        total_value = 0.0
        processing_stats = {
            'successful': 0,
            'no_results': 0,
            'errors': 0
        }

        print(f"📋 Loaded CSV with {total_cards} cards")
        print(f"📄 Cards to process: {list(df['Card Name'].values)}")

        for index, row in df.iterrows():
            card_name = row['Card Name']
            quantity = int(row['Quantity'])
            
            print(f"\n🎯 Processing card {index + 1}/{total_cards}: '{card_name}' (qty: {quantity})")
            
            progress = ((index + 1) / total_cards) * 100
            socketio.emit('progress_update', {
                'progress': progress, 
                'text': f"Processing ({index + 1}/{total_cards}): {card_name}"
            })

            avg_price, notes, active_url = get_ebay_average_price(card_name)
            
            if avg_price > 0:
                processing_stats['successful'] += 1
                print(f"✅ SUCCESS: Found price £{avg_price:.2f} for '{card_name}'")
            elif 'error' in notes.lower():
                processing_stats['errors'] += 1
                print(f"❌ ERROR: {notes}")
            else:
                processing_stats['no_results'] += 1
                print(f"⚠️  NO RESULTS: {notes}")
            
            total_row_value = avg_price * quantity
            total_value += total_row_value

            print(f"💷 Row calculation: £{avg_price:.2f} × {quantity} = £{total_row_value:.2f}")
            print(f"💰 Running total: £{total_value:.2f}")

            card_result = {
                'name': card_name,
                'quantity': quantity,
                'price': f"{CURRENCY_SYMBOL}{avg_price:.2f}",
                'total_value': f"{CURRENCY_SYMBOL}{total_row_value:.2f}",
                'notes': notes,
                'active_url': active_url,
                'success': avg_price > 0
            }
            socketio.emit('card_result', card_result)
            
            # Human-like delay between cards with some randomization
            base_delay = 2.0 if avg_price > 0 else 1.0
            random_delay = random.uniform(base_delay, base_delay + 1.5)
            print(f"⏱️  Waiting {random_delay:.1f}s before next request...")
            time.sleep(random_delay)
        
        print(f"\n" + "="*80)
        print("📊 SCRAPING COMPLETED - FINAL SUMMARY")
        print("="*80)
        print(f"💰 Total Collection Value: £{total_value:.2f}")
        print(f"📦 Total Cards Processed: {total_cards}")
        print(f"✅ Successful Lookups: {processing_stats['successful']}")
        print(f"⚠️  No Results: {processing_stats['no_results']}")
        print(f"❌ Errors: {processing_stats['errors']}")
        print(f"📈 Success Rate: {(processing_stats['successful'] / total_cards * 100):.1f}%")
        
        summary = {
            'total_value': f"{CURRENCY_SYMBOL}{total_value:.2f}",
            'card_count': total_cards,
            'successful': processing_stats['successful'],
            'no_results': processing_stats['no_results'],
            'errors': processing_stats['errors'],
            'success_rate': f"{(processing_stats['successful'] / total_cards * 100):.1f}%"
        }
        socketio.emit('scraping_complete', summary)
        print("🎉 Process completed successfully!")

    except FileNotFoundError:
        error_msg = f"ERROR: Input file '{INPUT_CSV}' not found."
        print(f"❌ {error_msg}")
        socketio.emit('error', {'message': error_msg})
    except Exception as e:
        error_msg = f"An unexpected error occurred: {e}"
        print(f"❌ {error_msg}")
        import traceback
        print(f"Full traceback:\n{traceback.format_exc()}")
        socketio.emit('error', {'message': error_msg})

if __name__ == '__main__':
    
    print("Starting Enhanced Flask server at http://127.0.0.1:5000")
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)