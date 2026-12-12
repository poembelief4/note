import java.awt.event.MouseEvent;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import javax.swing.SwingUtilities;

public class Endgames {
    record Ply(int index,int from,int to) {
        static String coord(int p){return "("+(p%9+1)+","+(p/9+1)+")";}
        public String toString(){return (index<16?"R":"B") + " " + coord(from)+" -> "+coord(to);}
    }
    record Node(Node prev, Ply move, byte[] state, long hash, double score) {}
    static BoardPanel board;
    static Piece[] pieces;
    static final int[] occ = new int[90];
    static final Map<String,List<Ply>> solutions = new LinkedHashMap<>();
    static final int[] priority={0,6,6,6,6,17,17,55,55,32,32,4,4,4,4,4};

    public static void main(String[] args) throws Exception {
        SwingUtilities.invokeAndWait(() -> {
            try { solve(Path.of(args[0])); }
            catch(Exception e){ throw new AssertionError(e); }
        });
    }

    static void solve(Path work) throws Exception {
        board=new BoardPanel();
        pieces=new Piece[32];
        for(int side=0;side<2;side++){
            var f=BoardPanel.class.getDeclaredField(side==0?"red_pieces":"black_pieces");
            f.setAccessible(true);
            System.arraycopy(f.get(board),0,pieces,side*16,16);
        }

        byte[] root=snapshot();
        Node start=new Node(null,null,root,hash(root),0);
        List<Node> layer=List.of(start);
        Set<Long> visited=new HashSet<>();
        for (int depth=0;depth<90 && solutions.size()<2;depth++) {
            boolean red=depth%2==0;
            int width=520;
            var next=new PriorityQueue<Node>(Comparator.comparingDouble(Node::score));
            var layerSeen=new HashSet<Long>();
            int least=15;
            for(Node node:layer){
                install(node.state);
                int nBlack=countBlack();
                least=Math.min(least,nBlack);
                List<Ply> available=moves(red);
                if(!red && available.isEmpty()){
                    record(node, board.is_in_check(false)?"checkmate":"stalemate",work);
                    if(solutions.size()==2) break;
                }
                for(Ply move:available){
                    int victim=occ[move.to];
                    if(victim==0||victim==16) continue;
                    push(move,victim);
                    int after=nBlack-(victim>16?1:0);
                    if(red && after<=1 && !board.has_legal_move(false)){
                        byte[] state=snapshot();
                        var child=new Node(node,move,state,hash(state),0);
                        record(child, board.is_in_check(false)?"checkmate":"stalemate",work);
                    }
                    double score=evaluate(after,!red);
                    if(next.size()<width || score>=next.peek().score-1){
                        byte[] state=snapshot();
                        long key=hash(state);
                        double adjusted=score + (key & 1023)/1024.0;
                        if((next.size()<width || adjusted>next.peek().score) && !visited.contains(key) && layerSeen.add(key)){
                            next.add(new Node(node, move,state,key,adjusted));
                            if(next.size()>width) next.poll();
                        }
                    }
                    pop(move,victim);
                    if (solutions.size()==2) break;
                }
                if (solutions.size()==2) break;
            }
            if(depth%4==1) System.out.println("Depth "+depth+" black material low="+least+" states="+layer.size());
            if(next.isEmpty()) break;
            layer=new ArrayList<>(next);
            for(Node nextState:layer) visited.add(nextState.hash);
        }
        System.out.println("SOLUTIONS " + solutions.keySet());
        if(solutions.size()!=2) throw new AssertionError("Need both endings");
    }

    static int countBlack(){
        int n=0;
        for(int i=17;i<32;i++) if(pieces[i].is_exist) n++;
        return n;
    }
    static int cell(Piece p){return (p.x-40)/50+(p.y-60)/50*9;}
    static void place(Piece p,int cell){p.set_position(40+50*(cell%9),60+50*(cell/9));}
    static byte[] snapshot(){
        byte[] state=new byte[32];
        for(int i=0;i<32;i++) state[i]=(byte)(pieces[i].is_exist?cell(pieces[i]):-1);
        return state;
    }
    static void install(byte[] state){
        Arrays.fill(occ,-1);
        for(int i=0;i<32;i++){
            pieces[i].is_exist=state[i]>=0;
            if(state[i]>=0){place(pieces[i],state[i]);occ[state[i]]=i;}
        }
    }
    static long hash(byte[] state){
        long h=1469598103934665603L;
        for(byte v:state) h=(h^(v+2))*1099511628211L;
        return h;
    }
    static void push(Ply m,int victim){
        occ[m.from]=-1;
        occ[m.to]=m.index;
        place(pieces[m.index],m.to);
        if(victim>=0) pieces[victim].is_exist=false;
    }
    static void pop(Ply m,int victim){
        occ[m.from]=m.index;
        occ[m.to]=victim;
        place(pieces[m.index],m.from);
        if(victim>=0) pieces[victim].is_exist=true;
    }
    static List<Ply> moves(boolean red){
        var moves=new ArrayList<Ply>(48);
        int start=red?0:16;
        for(int i=start;i<start+16;i++){
            Piece p=pieces[i];
            if(!p.is_exist) continue;
            int from=cell(p);
            for(int to=0;to<90;to++){
                if(to==from) continue;
                int o=occ[to];
                if(o>=0 && (o<16)==red) continue;
                if(board.is_legal_move(p,to%9-from%9,to/9-from/9)) moves.add(new Ply(i,from,to));
            }
        }
        return moves;
    }
    static double evaluate(int black,boolean afterBlack){
        int king=cell(pieces[16]), kx=king%9,ky=king/9;
        int strength=0, threat=0, close=0;
        for(int i=1;i<16;i++){
            if(!pieces[i].is_exist) continue;
            strength+=priority[i];
            if(i>=5 && i<=10){
                int a=cell(pieces[i]);
                int distance=Math.abs(a%9-kx)+Math.abs(a/9-ky);
                if(i==7||i==8) close+=45-4*distance;
                else close+=30-3*distance;
            }
        }
        if(black>0 && afterBlack){
            for(int j=17;j<32;j++){
                if(!pieces[j].is_exist) continue;
                int dest=cell(pieces[j]);
                for(int i=1;i<16;i++){
                    if(!pieces[i].is_exist) continue;
                    int src=cell(pieces[i]);
                    int dx=dest%9-src%9,dy=dest/9-src/9;
                    if(board.can_reach(pieces[i],dx,dy)) { threat+=29; break; }
                }
            }
        }
        return (15-black)*700+strength+close+threat;
    }

    static void click(BoardPanel b,int dest){
        b.dispatchEvent(new MouseEvent(b,MouseEvent.MOUSE_CLICKED,0,0,40+50*(dest%9),60+50*(dest/9),1,false,MouseEvent.BUTTON1));
    }
    static void act(BoardPanel b,Ply m){
        int n=b.create_save().moves().size();
        click(b,m.from);click(b,m.to);
        if(b.create_save().moves().size()!=n+1) throw new AssertionError("Could not replay "+m);
    }
    static void record(Node node,String outcome,Path work) throws Exception {
        if(solutions.containsKey(outcome)) return;
        var path=new ArrayList<Ply>();
        for(Node current=node;current.move!=null;current=current.prev) path.add(current.move);
        Collections.reverse(path);
        BoardPanel candidate=new BoardPanel();
        for(int i=0;i<path.size()-1;i++) act(candidate,path.get(i));
        GameSave before=candidate.create_save();
        SaveStore io=new SaveStore();
        io.save(outcome,new GameSave(before.red_turn(),before.pieces(),before.moves(),0));
        BoardPanel reloaded=BoardPanel.from_save(io.load(outcome));
        act(reloaded,path.getLast());
        var field=BoardPanel.class.getDeclaredField("end_message");
        field.setAccessible(true);
        String expect="Red wins by "+outcome;
        if(!expect.equals(field.get(reloaded))) throw new AssertionError("Wanted "+expect+" got "+field.get(reloaded));
        solutions.put(outcome,path);
        Files.copy(Path.of("saves",outcome+".txt"),work.resolve(outcome+".txt"));
        var recipe=new ArrayList<String>();
        for(int i=0;i<path.size();i++) recipe.add((i+1)+". "+path.get(i));
        Files.write(work.resolve(outcome+"-route.txt"),recipe);
        System.out.println("FOUND "+outcome+" length="+path.size()+" final="+path.getLast());
    }
}
