from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip

# Load your video
video = VideoFileClip("testingvideo.mp4")

# Load your logo image and place it at the center
logo = ImageClip("logo.png") \
    .set_duration(video.duration) \
    .resize(height=60) \
    .set_pos("center") \
    .set_opacity(0.8)

# Combine video and logo
final = CompositeVideoClip([video, logo])

# Export the final video
final.write_videofile("output_with_logo.mp4", codec="libx264", fps=video.fps)
