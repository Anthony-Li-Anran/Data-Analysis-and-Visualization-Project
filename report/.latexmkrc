# latexmk 配置文件：一键执行 XeLaTeX + BibTeX 完整编译
$pdf_mode = 5;
$xelatex = 'xelatex -interaction=nonstopmode -synctex=1 %O %S';
$bibtex_use = 2;
$clean_ext = 'synctex.gz fls fdb_latexmk bbl blg run.xml bcf nav snm vrb xdv';
