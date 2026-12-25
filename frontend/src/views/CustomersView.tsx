import { api } from "../api";
import { useAsync } from "../hooks";
import Dendrogram from "../components/Dendrogram";
import ProfileHeatmap from "../components/ProfileHeatmap";
import SilhouetteChart from "../components/SilhouetteChart";

export default function CustomersView() {
  const { data: seg, error } = useAsync(() => api.segments(), "segments");
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!seg) return <p className="muted">Clustering customers…</p>;
  return (
    <>
      <section className="lede">
        <p>
          <b>{seg.customers.toLocaleString("en-GB")} loyalty customers</b> fall into <b>{seg.k} segments</b> by how
          often they shop, what they buy and how much they rely on promotions.
        </p>
        <p className="meta">{seg.method} · {seg.features.length} features · silhouette {seg.silhouette.toFixed(2)}</p>
      </section>

      <ul className="segments">
        {seg.segments.map((s) => (
          <li key={s.id} className="segment">
            <div className="seg-head">
              <h3>{s.name}</h3>
              <span className="seg-size">{(s.share * 100).toFixed(0)}%</span>
            </div>
            <div className="share-bar" aria-hidden="true"><i style={{ width: `${s.share * 100}%` }} /></div>
            <p className="seg-n">{s.size.toLocaleString("en-GB")} customers</p>
            <p>{s.description}</p>
          </li>
        ))}
      </ul>

      <section className="panel" aria-labelledby="h-prof">
        <h2 id="h-prof" className="cap">How each segment differs <span>segment average ÷ all customers</span></h2>
        <ProfileHeatmap seg={seg} />
      </section>

      <div className="split">
        <section className="panel" aria-labelledby="h-tree">
          <h2 id="h-tree" className="cap">Clustering tree <span>Ward linkage</span></h2>
          <Dendrogram seg={seg} />
        </section>
        <section className="panel" aria-labelledby="h-sil">
          <h2 id="h-sil" className="cap">Choosing the number of segments <span>silhouette score</span></h2>
          <SilhouetteChart seg={seg} />
          <p className="note">
            Each number of segments from 3 to 8 is scored by silhouette: how much closer customers are to their own
            segment than to the next nearest. The highest score sets k. Low-volume customers' category shares are
            shrunk toward the average first, so three loaves don't make someone "100% bakery".
          </p>
        </section>
      </div>
    </>
  );
}
