from flask import Flask, render_template
from flask_socketio import SocketIO
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import statistics
import re

# --- FLASK APP INITIALIZATION ---
app = Flask(__name__)
# The secret key is needed for session management
app.config['SECRET_KEY'] = 'your-secret-key!' 
socketio = SocketIO(app)


# --- CONFIGURATION ---
INPUT_CSV = 'cards.csv'
EBAY_DOMAIN = 'https://www.ebay.co.uk'
CURRENCY_SYMBOL = '£'


# --- SCRAPER FUNCTION (your original code, slightly modified) ---
def get_ebay_sold_price(card_name):
    search_query = f"{card_name} Duel Masters"
    url = f"{EBAY_DOMAIN}/sch/i.html?_from=R40&_nkw={search_query.replace(' ', '+')}&_sacat=0&LH_Sold=1&LH_Complete=1"
    prices = []
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        price_elements = soup.select('span.s-item__price')

        for p in price_elements:
            price_text = p.get_text(strip=True)
            match = re.search(r'[\d,.]+', price_text)
            if match:
                price_value = float(match.group(0).replace(',', ''))
                prices.append(price_value)
        
        if not prices:
            return 0.0, url

        median_price = statistics.median(prices)
        return round(median_price, 2), url

    except Exception as e:
        print(f"  -> Error for {card_name}: {e}")
        return 0.0, url


# --- FLASK ROUTES AND WEBSOCKETS ---

# This function serves the main HTML page
@app.route('/')
def index():
    return render_template('index.html')

# This is the main event that starts the scraping process
@socketio.on('start_scraping')
def handle_start_scraping(data):
    print("Scraping process started from web client...")
    try:
        df = pd.read_csv(INPUT_CSV)
        total_cards = len(df)
        total_value = 0.0

        for index, row in df.iterrows():
            card_name = row['Card Name']
            quantity = int(row['Quantity'])
            
            # Send progress update to the frontend
            progress = ((index + 1) / total_cards) * 100
            socketio.emit('progress_update', {'progress': progress, 'text': f"Processing ({index + 1}/{total_cards}): {card_name}"})

            price, url = get_ebay_sold_price(card_name)
            total_row_value = price * quantity
            total_value += total_row_value

            # Send the result for this specific card back to the frontend
            card_result = {
                'name': card_name,
                'quantity': quantity,
                'price': f"{CURRENCY_SYMBOL}{price:.2f}",
                'total_value': f"{CURRENCY_SYMBOL}{total_row_value:.2f}",
                'url': url
            }
            socketio.emit('card_result', card_result)
            
            # Be respectful to eBay's servers
            time.sleep(1) 
        
        # Send the final summary
        summary = {
            'total_value': f"{CURRENCY_SYMBOL}{total_value:.2f}",
            'card_count': total_cards
        }
        socketio.emit('scraping_complete', summary)
        print("Scraping process completed successfully.")

    except FileNotFoundError:
        socketio.emit('error', {'message': f"ERROR: Input file not found! Make sure '{INPUT_CSV}' exists."})
    except Exception as e:
        socketio.emit('error', {'message': f"An unexpected error occurred: {e}"})


# This is the entry point to run our Flask web server
if __name__ == '__main__':
    print("Starting Flask server at http://127.0.0.1:5000")
    # In a development environment, allow unsafe Werkzeug is fine.
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)