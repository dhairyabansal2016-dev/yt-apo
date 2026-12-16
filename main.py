from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
import requests
import yt_dlp

app = FastAPI(title="YouTube Direct Stream API")

# Reusable configuration using our successful VR client parameters
YDL_OPTS = {
    'format': 'best[vcodec!=none][acodec!=none]/best',
    'js_runtimes': {
        'node': {}
    },
    'extractor_args': {
        'youtube': {
            'player_client': ['tv_samsung'],
            'skip': ['web', 'web_safari']
        }
    },
    'quiet': True
}

def extract_url(video_id: str) -> str:
    """Helper function to fetch the raw googlevideo link."""
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
        try:
            info = ydl.extract_info(video_url, download=False)
            return info.get('url')
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")

@app.get("/get-url")
async def get_direct_url(id: str = Query(..., description="The YouTube Video ID")):
    """Returns the raw, IP-bound YouTube CDN stream URL."""
    url = extract_url(id)
    return {"video_id": id, "direct_url": url}

@app.get("/stream")
async def stream_video(id: str = Query(..., description="The YouTube Video ID")):
    """Proxies the video stream binary data so any external IP can view it."""
    real_url = extract_url(id)
    
    # Mirror request headers to keep YouTube's security happy
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    }
    
    # Request the data from YouTube from the server side
    yt_response = requests.get(real_url, headers=headers, stream=True)
    
    if yt_response.status_code != 200:
        raise HTTPException(status_code=yt_response.status_code, detail="YouTube rejected stream proxy request")

    # Generator to stream the file in chunks without filling up system RAM
    def chunk_generator():
        for chunk in yt_response.iter_content(chunk_size=1024 * 64):  # 64 KB chunks
            if chunk:
                yield chunk

    return StreamingResponse(
        chunk_generator(),
        media_type="video/mp4",
        headers={"Content-Disposition": f"inline; filename=\"{id}.mp4\""}
    )

if __name__ == "__main__":
    import uvicorn
    # Starts the local development API server
    uvicorn.run(app, host="0.0.0.0", port=8000)
