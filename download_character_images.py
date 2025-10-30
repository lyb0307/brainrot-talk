#!/usr/bin/env python3
"""
Download all brainrot character images from characters_list.json
"""

import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import requests

# Set custom CA certificate for enterprise SSL
os.environ['REQUESTS_CA_BUNDLE'] = '/Users/liangyibing/EnterpriseCertificates.pem'
os.environ['SSL_CERT_FILE'] = '/Users/liangyibing/EnterpriseCertificates.pem'


def sanitize_filename(name):
    """Convert character name to a safe filename."""
    # Remove special characters, keep only alphanumeric and spaces
    safe_name = re.sub(r'[^\w\s-]', '', name)
    # Replace spaces with underscores
    safe_name = safe_name.replace(' ', '_')
    # Convert to lowercase
    safe_name = safe_name.lower()
    # Remove multiple underscores
    safe_name = re.sub(r'_+', '_', safe_name)
    return safe_name.strip('_')


def get_file_extension(url):
    """Extract file extension from URL."""
    parsed = urlparse(url)
    path = parsed.path
    # Get extension from path
    ext = os.path.splitext(path)[1]
    # Handle .webp.png cases
    if ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
        return ext
    # Default to .png if no extension found
    return '.png'


def download_image(url, filepath):
    """Download an image from URL to filepath."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        with open(filepath, 'wb') as f:
            f.write(response.content)

        return True
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def main():
    """Download all character images."""
    # Load characters list
    with open('characters_list.json', 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Create output directory
    output_dir = Path('character_images')
    output_dir.mkdir(exist_ok=True)

    print(f"📥 Downloading character images to: {output_dir}/")
    print(f"{'='*60}")

    # Combine all characters
    all_characters = data['top5_characters'] + data['well_known_characters']

    success_count = 0
    skip_count = 0
    fail_count = 0

    for i, char in enumerate(all_characters, 1):
        name = char.get('name', '')
        # Use thumbnail image (image_url) instead of full size for emojis
        image_url = char.get('image_url', '')

        # Skip if no name or no image URL
        if not name or not image_url:
            print(f"{i:2d}. ⏭️  Skipping (no name or URL)")
            skip_count += 1
            continue

        # Create safe filename
        safe_name = sanitize_filename(name)
        extension = get_file_extension(image_url)
        filename = f"{safe_name}{extension}"
        filepath = output_dir / filename

        # Check if already downloaded
        if filepath.exists():
            print(f"{i:2d}. ⏭️  {name:<35} (already exists)")
            skip_count += 1
            continue

        # Download
        print(f"{i:2d}. 📥 {name:<35} ", end='', flush=True)

        if download_image(image_url, filepath):
            file_size = filepath.stat().st_size / 1024  # KB
            print(f"✅ ({file_size:.1f} KB)")
            success_count += 1
        else:
            fail_count += 1

    # Summary
    print(f"{'='*60}")
    print(f"✅ Downloaded: {success_count}")
    print(f"⏭️  Skipped: {skip_count}")
    print(f"❌ Failed: {fail_count}")
    print(f"📁 Images saved to: {output_dir.absolute()}/")

    # Create a mapping file for Slack emoji names
    print(f"\n{'='*60}")
    print("Creating emoji mapping file...")

    mapping = []
    for char in all_characters:
        name = char.get('name', '')
        if name:
            safe_name = sanitize_filename(name)
            # Use thumbnail image (image_url) for emoji size
            extension = get_file_extension(char.get('image_url', ''))
            filename = f"{safe_name}{extension}"
            filepath = output_dir / filename

            if filepath.exists():
                mapping.append({
                    "character_name": name,
                    "emoji_name": safe_name,  # This will be the Slack emoji name
                    "filename": filename
                })

    # Save mapping
    mapping_file = output_dir / "emoji_mapping.json"
    with open(mapping_file, 'w', encoding='utf-8') as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)

    print(f"✅ Saved emoji mapping to: {mapping_file}")

    if mapping:
        print(f"\n💡 Use emoji names like: :{mapping[0]['emoji_name']}: in Slack")
    else:
        print(f"\n⚠️  No images were downloaded successfully")


if __name__ == "__main__":
    main()
