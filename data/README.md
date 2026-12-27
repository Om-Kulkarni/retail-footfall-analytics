# The clip

The project uses one clip from the [MEVA dataset](https://mevadata.org):

`2018-03-15.15-40-00.15-45-00.school.G421.r13`

It is five minutes long, 1920x1072 at 30 frames per second. Only 1:00 to 2:00 is used.

1. Download [the .avi file](https://mevadata-public-01.s3.amazonaws.com/drops-123-r13/2018-03-15/15/2018-03-15.15-40-00.15-45-00.school.G421.r13.avi)
   (about 150 MB) from MEVA's public storage.
2. Save it as an MP4 in this folder. This copies the video without changing the picture:

   ```
   ffmpeg -i 2018-03-15.15-40-00.15-45-00.school.G421.r13.avi -c copy data/meva-cafe.mp4
   ```

   Without ffmpeg, put the `.avi` file here and change `video:` in `configs/meva-cafe.yaml` to its name.

Videos in this folder are ignored by git.

## Licence

MEVA video is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit MEVA if
you publish anything made from it, and say what you changed.
