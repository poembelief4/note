package swings3.task2;


import java.awt.*;

public class Rectangle extends Shape  implements Comparable<Rectangle>{

    // TODO implement Colorable and Comparable<Rectangle>

    private int width;
    private int height;
    int area;

    public Rectangle(int width, int height) {
        this.height = height;
        this.width = width;
        area=height*width;
        if(width != height){
            this.color = Color.GREEN;
        }

    }

    public Rectangle(int x, int y, int width, int height) {
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
        area=height*width;
        this.color = Color.GRAY;

    }

    @Override
    public void draw(Graphics2D g2d) {
        g2d.setColor(color);
        g2d.fillRect(x, y, width, height);
    }

    @Override
    public String getShapeName() {
        return width == height? "Square":"Rectangle";
    }

    @Override
    public int getSize(){
        return width;
    }

    public int getWidth() {
        return width;
    }

    public int getHeight() {
        return height;
    }

    public int compareTo(Rectangle o){
        int ans=0;
        if(o.area!=this.area) ans=o.area-this.area;
        else ans=this.x-o.x;
        return ans;
    }

}