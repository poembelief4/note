package swings2.practice;

import java.awt.*;
import java.util.Random;

public class Triangle extends Shape {
    private final Random random=new Random();
    private final int edge = 50;

    public Triangle() {
        super();
        this.color = Color.BLUE;
    }

    @Override
    public void draw(Graphics2D g2d) {
        g2d.setColor(color);
        int[] xPoints = {x, x + edge/2, x + edge};
        int[] yPoints = {y + edge, y, y + edge};
        g2d.fillPolygon(xPoints, yPoints, 3);
    }

    @Override
    public String getShapeName() {
        return "Triangle";
    }

    @Override
    public int getSize(){
        return edge;
    }

    @Override
    public void shift(){
        color=new Color(
                random.nextInt(256),
                random.nextInt(256),
                random.nextInt(256)
                );
    }

    @Override
    public void reset(){
        color=Color.BLUE;
    }
}