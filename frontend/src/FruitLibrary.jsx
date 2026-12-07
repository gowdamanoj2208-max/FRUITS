import React, { useMemo, useState } from 'react';
import { ArrowRight, Dices, Search, Sprout } from 'lucide-react';
import { FRUIT_CATALOG, FRUIT_GROUPS } from './data/fruits';
import './fruit-library.css';

export default function FruitLibrary() {
  const [query, setQuery] = useState('');
  const [group, setGroup] = useState('All fruits');
  const [spotlight, setSpotlight] = useState(() => FRUIT_CATALOG[(new Date().getDate() + 11) % FRUIT_CATALOG.length]);
  const fruits = useMemo(() => {
    const term = query.trim().toLocaleLowerCase();
    return FRUIT_CATALOG.filter((fruit) => {
      const matchesGroup = group === 'All fruits' || fruit.group === group;
      const searchable = `${fruit.name} ${fruit.group} ${fruit.flavor} ${fruit.nutrients}`.toLocaleLowerCase();
      return matchesGroup && (!term || searchable.includes(term));
    });
  }, [group, query]);
  function surpriseMe() {
    const options = FRUIT_CATALOG.filter((fruit) => fruit.name !== spotlight.name);
    setSpotlight(options[Math.floor(Math.random() * options.length)]);
    setQuery('');
    setGroup('All fruits');
  }

  return <div className="content">
    <PageHead eyebrow="FRUITIQ REFERENCE LIBRARY" title={<>Good fruit <em>know-how.</em></>} sub={`Browse ${FRUIT_CATALOG.length} common fruit profiles, with practical ripeness and storage notes.`} />
    <div className="fruit-library-note"><Sprout size={17}/><span>This expanded reference library includes fruits from many regions. Photo recognition is a separate experimental model with a limited set of common fruit labels, so a fruit can appear here without being recognizable in a scan.</span></div>
    <section className="fruit-spotlight" aria-label="Fruit spotlight">
      <div className="spotlight-mark" aria-hidden="true">{spotlight.emoji}</div>
      <div className="spotlight-copy"><span>FRUIT SPOTLIGHT · {spotlight.group.toUpperCase()}</span><h2>{spotlight.name}</h2><p>{spotlight.flavor} · {spotlight.nutrients}</p></div>
      <button className="spotlight-shuffle" onClick={surpriseMe}><Dices size={15}/> Surprise me</button>
      <button className="spotlight-jump" onClick={() => {setQuery(spotlight.name);setGroup('All fruits')}} aria-label={`Find ${spotlight.name} in the library`}><ArrowRight size={18}/></button>
    </section>
    <div className="fruit-library-tools">
      <label className="fruit-search"><Search size={16}/><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search fruit, flavor, or nutrient" aria-label="Search fruit library"/></label>
      <span className="fruit-count">Showing <b>{fruits.length}</b> of {FRUIT_CATALOG.length} fruits</span>
    </div>
    <div className="fruit-group-filters" role="group" aria-label="Filter fruits by group">
      {FRUIT_GROUPS.map((item) => <button key={item} className={group === item ? 'active' : ''} onClick={() => setGroup(item)}>{item}</button>)}
    </div>
    {fruits.length ? <div className="fruit-library-grid">{fruits.map((fruit) => <article className="card fruit-profile" key={fruit.name}>
      <div className="fruit-profile-head"><span className="fruit-profile-emoji" aria-hidden="true">{fruit.emoji}</span><span className="fruit-category">{fruit.group}</span></div>
      <h2>{fruit.name}</h2>
      <p className="fruit-flavor">{fruit.flavor}</p>
      <dl><div><dt>Ripeness cues</dt><dd>{fruit.ripe}</dd></div><div><dt>Storage</dt><dd>{fruit.store}</dd></div><div><dt>Typical nutrients</dt><dd>{fruit.nutrients}</dd></div></dl>
    </article>)}</div> : <div className="card fruit-empty"><h3>No fruit matches that search.</h3><p>Try a different name, flavor, nutrient, or fruit group.</p></div>}
    <p className="source-note">General household guidance varies by variety and region. Nutrient highlights are qualitative, not serving-size values. Sources: <a href="https://fdc.nal.usda.gov/" target="_blank" rel="noreferrer">USDA FoodData Central</a> · <a href="https://extension.umn.edu/food/preparing/cooking-at-home/food-preservation/freezing/freezing-fruit" target="_blank" rel="noreferrer">University of Minnesota Extension</a> · <a href="https://www.foodsafety.gov/food-safety-charts/cold-food-storage-charts" target="_blank" rel="noreferrer">FoodSafety.gov</a>.</p>
  </div>;
}

function PageHead({ eyebrow, title, sub }) {
  return <div className="page-head"><div><div className="eyebrow"><i/>{eyebrow}</div><h1>{title}</h1><p>{sub}</p></div></div>;
}
