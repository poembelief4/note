package swings1;

import java.awt.*;

public class Diamond extends Shape{
    public Diamond(){
        this.color= Color.PINK;
    }
    @Override
    public void draw(Graphics2D g2d){
        g2d.setColor(color);
        int[] xPoints={x,x+25,x+50,x+25};
        int[] yPoints={y+25,y,y+25,y+50};
        g2d.fillPolygon(xPoints, yPoints,4);
    }

    @Override
    public String getShapeName(){
        return "Diamond";
    }
}
