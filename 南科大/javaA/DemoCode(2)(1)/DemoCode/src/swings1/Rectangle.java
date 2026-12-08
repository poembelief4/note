package swings1;

import java.awt.*;

public class Rectangle extends Shape{
    public Rectangle(){
        this.color= Color.GREEN;
    }
    @Override
    public void draw(Graphics2D g2d){
        g2d.setColor(color);
        g2d.fillRect(x, y, 70, 50);
    }
    @Override
    public String getShapeName(){
        return "Rectangle";
    }
}
