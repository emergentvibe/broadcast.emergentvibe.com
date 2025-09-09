import asyncio
import os
import yt_dlp
from pathlib import Path
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse
import re

from ..core.config import settings


class DownloadService:
    def __init__(self):
        self.download_path = Path(settings.download_path)
        self.download_path.mkdir(parents=True, exist_ok=True)
    
    def is_valid_url(self, url: str) -> bool:
        """Validate if URL is from supported platforms"""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            # Check for SoundCloud
            if 'soundcloud.com' in domain:
                return True
            
            # Check for YouTube
            if any(yt_domain in domain for yt_domain in ['youtube.com', 'youtu.be', 'm.youtube.com']):
                return True
                
            return False
        except Exception:
            return False
    
    def get_platform(self, url: str) -> str:
        """Determine platform from URL"""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        
        if 'soundcloud.com' in domain:
            return 'soundcloud'
        elif any(yt_domain in domain for yt_domain in ['youtube.com', 'youtu.be', 'm.youtube.com']):
            return 'youtube'
        else:
            raise ValueError(f"Unsupported platform: {domain}")
    
    async def extract_channel_metadata(self, channel_url: str) -> Dict[str, Any]:
        """Extract channel metadata without downloading"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'skip_download': True,
        }
        
        def _extract():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                return ydl.extract_info(channel_url, download=False)
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, _extract)
        
        if not info:
            raise ValueError("Could not extract channel metadata from URL")
        
        platform = self.get_platform(channel_url)
        
        # Extract channel info based on platform
        if platform == 'youtube':
            # For YouTube channels
            channel_id = info.get('channel_id', '')
            name = info.get('uploader', info.get('channel', 'Unknown Channel'))
            
            # If no channel_id found, try to extract from URL
            if not channel_id:
                if '/channel/' in channel_url:
                    channel_id = channel_url.split('/channel/')[-1].split('/')[0]
                elif '/c/' in channel_url:
                    # For custom URLs, we'll use the custom part as ID
                    channel_id = channel_url.split('/c/')[-1].split('/')[0]
                elif '/@' in channel_url:
                    channel_id = channel_url.split('/@')[-1].split('/')[0]
                else:
                    channel_id = 'unknown'
            
        elif platform == 'soundcloud':
            # For SoundCloud users
            channel_id = info.get('uploader_id', '')
            name = info.get('uploader', 'Unknown Artist')
            
            # If no uploader_id found, try to extract from URL
            if not channel_id:
                if '/soundcloud.com/' in channel_url:
                    channel_id = channel_url.split('/soundcloud.com/')[-1].split('/')[0]
                else:
                    channel_id = 'unknown'
        
        else:
            raise ValueError(f"Unsupported platform for channel: {platform}")
        
        metadata = {
            'name': name,
            'platform': platform,
            'channel_id': channel_id,
            'channel_url': channel_url,
        }
        
        return metadata
    
    async def fetch_channel_content(self, channel_url: str) -> List[Dict[str, Any]]:
        """Fetch recent content from a YouTube channel or SoundCloud user"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,
            'skip_download': True,
            'playlist_items': '1-20',  # Get last 20 items
        }
        
        def _extract():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                return ydl.extract_info(channel_url, download=False)
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, _extract)
        
        if not info:
            raise ValueError("Could not extract channel content from URL")
        
        # Extract entries from the channel/user
        entries = info.get('entries', [])
        if not entries:
            return []
            
        # Process each entry
        content_items = []
        for entry in entries:
            if not entry:
                continue
                
            # Extract relevant metadata
            content_item = {
                'url': entry.get('url', ''),
                'title': entry.get('title', 'Unknown Title'),
                'uploader': entry.get('uploader', 'Unknown Artist'),
                'duration': entry.get('duration', 0),
                'description': entry.get('description', ''),
                'tags': entry.get('tags', []) or [],
                'thumbnail': entry.get('thumbnail', ''),
                'upload_date': entry.get('upload_date', ''),
                'view_count': entry.get('view_count', 0),
                'like_count': entry.get('like_count', 0),
            }
            
            # For SoundCloud, try to get more detailed info
            if self.get_platform(channel_url) == 'soundcloud':
                if entry.get('creator'):
                    content_item['uploader'] = entry.get('creator')
                elif entry.get('channel'):
                    content_item['uploader'] = entry.get('channel')
                    
            content_items.append(content_item)
            
        return content_items
    
    async def extract_metadata(self, url: str) -> Dict[str, Any]:
        """Extract metadata without downloading"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'skip_download': True,
        }
        
        def _extract():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                return ydl.extract_info(url, download=False)
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, _extract)
        
        if not info:
            raise ValueError("Could not extract metadata from URL")
        
        # Check duration
        duration = info.get('duration', 0)
        if duration > settings.max_duration_seconds:
            raise ValueError(f"Track too long: {duration}s (max: {settings.max_duration_seconds}s)")
        
        # Extract relevant metadata
        metadata = {
            'title': info.get('title', 'Unknown Title'),
            'artist': info.get('uploader', 'Unknown Artist'),
            'duration': duration,
            'description': info.get('description', ''),
            'tags': info.get('tags', []) or [],
            'thumbnail_url': info.get('thumbnail', ''),
            'platform': self.get_platform(url),
            'original_url': url,
        }
        
        # For SoundCloud, try to get more detailed info
        if metadata['platform'] == 'soundcloud':
            # Sometimes artist info is in different fields for SoundCloud
            if info.get('creator'):
                metadata['artist'] = info.get('creator')
            elif info.get('channel'):
                metadata['artist'] = info.get('channel')
        
        return metadata
    
    async def download_audio(self, url: str, track_id: int) -> str:
        """Download audio file and return local path"""
        filename = f"track_{track_id}"
        output_path = self.download_path / filename
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': str(output_path) + '.%(ext)s',
            'extractaudio': True,
            'audioformat': 'mp3',
            'audioquality': '192K',
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        }
        
        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
                # Find the downloaded file
                for ext in ['mp3', 'wav', 'm4a', 'webm']:
                    potential_file = output_path.with_suffix(f'.{ext}')
                    if potential_file.exists():
                        return str(potential_file)
                raise FileNotFoundError("Downloaded file not found")
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        file_path = await loop.run_in_executor(None, _download)
        
        return file_path
    
    def cleanup_file(self, file_path: str) -> None:
        """Remove downloaded file"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error cleaning up file {file_path}: {e}")


# Global instance
download_service = DownloadService()

