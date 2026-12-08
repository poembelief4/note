package swings3.task1;
import java.awt.*;

public abstract class Shape implements Colorable{
    int x;
    int y;
    Color color;

    Color[] palette;

    public Shape() {
        this.color = Color.BLACK;
    }

    public void setPosition(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public abstract int getSize();

    public abstract void draw(Graphics2D g2d);

    public abstract String getShapeName();


    @Override
    public void useColorPalette(int paletteIndex) {

        if (paletteIndex < 0){
            paletteIndex = 0;
        }
        if (paletteIndex >= palette.length){
            paletteIndex = paletteIndex % palette.length;
        }
        this.color = palette[paletteIndex];
    }

    @Override
    public void setColorPalettes(Color[] colors) {
        this.palette = colors;
    }

    @Override
    public Color getColor(){
        return this.color;
    }

}