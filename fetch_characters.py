#!/usr/bin/env python3
"""
Fetch Italian Brainrot characters with star marks from the wiki.
Extracts characters marked with Star-top5.png and Star-wk.png.
"""

import json
import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup


def fetch_characters():
    """Fetch and parse characters from the wiki."""
    url = "https://italianbrainrot.miraheze.org/wiki/List_of_characters"

    print(f"Fetching page: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    response = requests.get(url, headers=headers)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, 'html.parser')

    characters = {
        "top5": [],
        "well_known": []
    }

    # Find Top 5 characters
    print("\n=== Extracting Top 5 Characters ===")
    top5_stars = soup.find_all('img', src=lambda x: x and 'Star-top5.png' in x)
    for star in top5_stars:
        li = star.find_parent('li')
        if li:
            char = extract_character_from_li(li)
            if char and char['name'] != '-':  # Skip legend entries
                characters["top5"].append(char)
                print(f"✓ {char['name']}")

    # Find Well Known characters
    print("\n=== Extracting Well Known Characters ===")
    wk_stars = soup.find_all('img', src=lambda x: x and 'Star-wk.png' in x)
    for star in wk_stars:
        li = star.find_parent('li')
        if li:
            char = extract_character_from_li(li)
            if char and char['name'] != '-':  # Skip legend entries
                characters["well_known"].append(char)
                print(f"✓ {char['name']}")

    return characters


def extract_character_from_li(li):
    """Extract character info from a list item."""
    try:
        # Find character name from link
        link = li.find('a', href=lambda x: x and '/wiki/' in x and 'File:' not in x and 'Star-' not in x)
        if not link:
            return None

        name = link.get_text(strip=True)

        # Skip if it's just a description (legend entries often start with "-")
        if name.startswith('-') or 'brainrot' in name.lower():
            return None

        # Find character image (first non-star, non-flag image)
        character_img = None
        imgs = li.find_all('img')
        for img in imgs:
            src = img.get('src', '')
            # Skip star icons and small flag images
            if ('Star-' not in src and
                'Flag_of_' not in src and
                'Reference.png' not in src and
                re.search(r'\.(jpg|png|jpeg|gif)', src, re.I)):
                character_img = src
                break

        # Convert image URLs
        image_url = None
        image_full_url = None
        if character_img:
            if character_img.startswith('//'):
                character_img = 'https:' + character_img
            elif character_img.startswith('/'):
                character_img = 'https://italianbrainrot.miraheze.org' + character_img

            image_url = character_img

            # Try to construct full-size image URL
            if '/thumb/' in character_img:
                # Remove /thumb/ and the size specification
                image_full_url = re.sub(r'/thumb(/[^/]+/[^/]+/[^/]+)/\d+px-[^/]+$', r'\1', character_img)
            else:
                image_full_url = character_img

        # Get wiki page URL
        wiki_url = None
        if link:
            href = link.get('href', '')
            if href.startswith('/'):
                wiki_url = 'https://italianbrainrot.miraheze.org' + href
            else:
                wiki_url = href

        return {
            "name": name,
            "wiki_url": wiki_url,
            "image_url": image_url,
            "image_full_url": image_full_url
        }
    except Exception as e:
        print(f"  Error extracting character: {e}")
        return None


def main():
    """Main function."""
    try:
        characters = fetch_characters()

        output = {
            "top5_characters": characters["top5"],
            "well_known_characters": characters["well_known"],
            "metadata": {
                "source": "https://italianbrainrot.miraheze.org/wiki/List_of_characters",
                "criteria": {
                    "top5": "Characters marked with Star-top5.png icon (top 5 most popular)",
                    "well_known": "Characters marked with Star-wk.png icon (well known/popular)"
                },
                "fetched_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_top5": len(characters["top5"]),
                "total_well_known": len(characters["well_known"]),
                "total_characters": len(characters["top5"]) + len(characters["well_known"])
            }
        }

        # Save to file
        output_file = "characters_list.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        print(f"\n{'='*50}")
        print(f"✓ Saved {len(characters['top5'])} Top 5 characters")
        print(f"✓ Saved {len(characters['well_known'])} Well Known characters")
        print(f"✓ Total: {len(characters['top5']) + len(characters['well_known'])} characters")
        print(f"✓ Output saved to: {output_file}")
        print(f"{'='*50}")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
