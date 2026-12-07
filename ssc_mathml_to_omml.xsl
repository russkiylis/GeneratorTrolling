<?xml version="1.0" encoding="UTF-8"?>
<!-- Calculator presentation MathML converted to editable Office Math. -->
<xsl:stylesheet version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:mm="http://www.w3.org/1998/Math/MathML"
  xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"
  exclude-result-prefixes="mm">

  <xsl:template match="mm:math">
    <m:oMath><xsl:apply-templates select="*"/></m:oMath>
  </xsl:template>

  <xsl:template match="mm:mrow">
    <xsl:apply-templates select="*"/>
  </xsl:template>

  <xsl:template match="mm:mi | mm:mn | mm:mo | mm:mtext">
    <m:r>
      <m:rPr>
        <xsl:choose>
          <xsl:when test="self::mm:mi"><m:sty m:val="i"/></xsl:when>
          <xsl:when test="self::mm:mtext"><m:nor/></xsl:when>
          <xsl:otherwise><m:sty m:val="p"/></xsl:otherwise>
        </xsl:choose>
      </m:rPr>
      <m:t xml:space="preserve"><xsl:value-of select="."/></m:t>
    </m:r>
  </xsl:template>

  <xsl:template match="mm:mfrac[count(*)=2]">
    <m:f>
      <m:num><xsl:apply-templates select="*[1]"/></m:num>
      <m:den><xsl:apply-templates select="*[2]"/></m:den>
    </m:f>
  </xsl:template>

  <xsl:template match="mm:msqrt">
    <m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/>
      <m:e><xsl:apply-templates select="*"/></m:e>
    </m:rad>
  </xsl:template>

  <xsl:template match="mm:mroot[count(*)=2]">
    <m:rad>
      <m:deg><xsl:apply-templates select="*[2]"/></m:deg>
      <m:e><xsl:apply-templates select="*[1]"/></m:e>
    </m:rad>
  </xsl:template>

  <xsl:template match="mm:msub[count(*)=2]">
    <m:sSub>
      <m:e><xsl:apply-templates select="*[1]"/></m:e>
      <m:sub><xsl:apply-templates select="*[2]"/></m:sub>
    </m:sSub>
  </xsl:template>

  <xsl:template match="mm:msup[count(*)=2]">
    <m:sSup>
      <m:e><xsl:apply-templates select="*[1]"/></m:e>
      <m:sup><xsl:apply-templates select="*[2]"/></m:sup>
    </m:sSup>
  </xsl:template>

  <!-- _sum() emits one row containing the bounded operator and its operand. -->
  <xsl:template match="mm:mrow[count(*)=2 and *[1][self::mm:munderover and count(*)=3 and mm:mo[.='∑']]]">
    <m:nary>
      <m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>
      <m:sub><xsl:apply-templates select="mm:munderover/*[2]"/></m:sub>
      <m:sup><xsl:apply-templates select="mm:munderover/*[3]"/></m:sup>
      <m:e><xsl:apply-templates select="*[2]"/></m:e>
    </m:nary>
  </xsl:template>

  <xsl:template match="*">
    <xsl:message terminate="yes">Неподдерживаемый узел формулы: <xsl:value-of select="name()"/></xsl:message>
  </xsl:template>
</xsl:stylesheet>
