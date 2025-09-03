import requests
from bs4 import BeautifulSoup
import time
import random
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def scrape_ebay_prices(url):
    """
    Scrapes the prices of product listings from a given eBay search results URL.
    Args:
        url (str): The URL of the eBay search results page.
    """
    print(f"Starting to scrape: {url}\n")
   
    # --- Step 1: Set up session with retry strategy and human-like headers ---
    session = requests.Session()
    
    # Configure retry strategy
    retry_strategy = Retry(
        total=3,
        backoff_factor=2,  # Wait 2^x * backoff_factor seconds between retries
        status_forcelist=[429, 500, 502, 503, 504],
    )
    
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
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
    }
    
    # Add random delay before starting (simulate user thinking time)
    initial_delay = random.uniform(2, 5)
    print(f"Waiting {initial_delay:.1f} seconds before starting...")
    time.sleep(initial_delay)
   
    try:
        # Make request with timeout
        response = session.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        print(f"Successfully fetched page (Status: {response.status_code})")
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching the URL: {e}")
        return
        
    # Add delay after request (simulate page loading time)
    processing_delay = random.uniform(1, 3)
    time.sleep(processing_delay)
    
    # --- Step 2: Parse the HTML content ---
    soup = BeautifulSoup(response.text, 'html.parser')
    with open("extracted.html", "w", encoding='utf-8') as f:
        f.write(str(soup))
        print("Successfully completed file write.")

    # --- Step 3: Find all product listings (Corrected Selector) ---
    # The class for listings has changed from 's-item' to 's-card'.
    # Using a CSS selector for more precision.
    listings = soup.select('ul.srp-results > li.s-card')
   
    if not listings:
        print("No listings found with the specified class. The page structure may have changed.")
        # Writing the soup to a file is helpful for debugging, so we keep it.
        with open("no_listings_found.html", "w", encoding='utf-8') as f:
            f.write(str(soup))
        return
        
    print(f"Found {len(listings)} listings. Extracting prices...\n")
   
    prices = []
    
    # --- Step 4: Loop through each listing with human-like delays ---
    for i, listing in enumerate(listings):
        # Add random delay between processing items (simulate reading time)
        if i > 0:  # Don't delay before first item
            item_delay = random.uniform(0.5, 2.0)
            time.sleep(item_delay)

        # --- Corrected Price Extraction Logic ---
        # The price is now inside a div with class 's-card__attribute-row'
        price_container = listing.select_one('.s-card__attribute-row')
        
        # Check if the container was found and if it actually contains a price span
        if price_container and price_container.find('span', class_='s-card__price'):
            # Use get_text with a separator to correctly handle price ranges
            price_text = price_container.get_text(separator=' ', strip=True)
           
            # The original logic for handling " to " is still effective
            if ' to ' in price_text:
                price_range = price_text.split(' to ')
                price_value = f"{price_range[0].strip()} - {price_range[1].strip()}"
            else:
                price_value = price_text
               
            prices.append(price_value)
            print(f"Listing {i+1}: Price is {price_value}")
        else:
            prices.append('Price not found')
            print(f"Listing {i+1}: Price not found")
            
        # Occasionally add longer pauses (simulate user getting distracted)
        if random.random() < 0.1:  # 10% chance
            longer_pause = random.uniform(3, 7)
            print(f"Taking a longer pause ({longer_pause:.1f}s)...")
            time.sleep(longer_pause)
    
    # Final delay before completing (simulate user reviewing results)
    final_delay = random.uniform(1, 3)
    time.sleep(final_delay)
    
    print("\n--- Scraping complete ---")
    print("All extracted prices:")
    for price in prices:
        print(f"  - {price}")
   
    # Close session
    session.close()
    return prices

def scrape_with_rate_limiting(urls, delay_range=(5, 15)):
    """
    Scrape multiple URLs with rate limiting between requests.
    
    Args:
        urls (list): List of URLs to scrape
        delay_range (tuple): Min and max seconds to wait between requests
    """
    all_results = {}
    
    for i, url in enumerate(urls):
        print(f"\n{'='*60}")
        print(f"Processing URL {i+1}/{len(urls)}")
        print(f"{'='*60}")
        
        results = scrape_ebay_prices(url)
        all_results[url] = results
        
        # Add delay between different URLs (except for the last one)
        if i < len(urls) - 1:
            delay = random.uniform(delay_range[0], delay_range[1])
            print(f"\nWaiting {delay:.1f} seconds before next URL...")
            time.sleep(delay)
    
    return all_results

# --- Main execution block ---
if __name__ == '__main__':
    # Single URL example
    ebay_url = 'https://www.ebay.co.uk/sch/i.html?_from=R40&_nkw=hunter+fish+duel+masters&_sacat=0&LH_BIN=1'
    
    # For single URL
    extracted_prices = scrape_ebay_prices(ebay_url)
    
    # For multiple URLs with rate limiting (uncomment to use)
    # urls = [
    #     'https://www.ebay.co.uk/sch/i.html?_from=R40&_nkw=hunter+fish+duel+masters&_sacat=0&LH_BIN=1',
    #     'https://www.ebay.co.uk/sch/i.html?_from=R40&_nkw=pokemon+cards&_sacat=0&LH_BIN=1'
    # ]
    # all_results = scrape_with_rate_limiting(urls, delay_range=(10, 20))