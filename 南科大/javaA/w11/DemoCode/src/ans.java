import java.awt.*;

class Shape {
    protected Color color;
    protected int x;
    protected int y;

    public Shape() {
        // Default color is black
        this.color = Color.BLACK;
    }

    public void setPosition(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public void setColor(Color color) {
        this.color = color;
    }

    // Base method for drawing
    public void draw(Graphics2D g2d) {
        g2d.setColor(color);
        // Default shape is a square
        g2d.fillRect(x, y, 50, 50);
    }

    // Base method for getting shape name
    public String getShapeName() {
        return "Shape";
    }
}

class Diamond extends Shape{
    public Diamond(){
        this.color= Color.GREEN;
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

class Rectangle extends Shape{
    public Rectangle(){
        this.color= Color.GRAY;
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