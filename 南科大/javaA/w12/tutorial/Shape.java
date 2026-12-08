package swings2.tutorial;

import java.awt.*;

public abstract class Shape {
    int x;
    int y;
    Color color;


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


}